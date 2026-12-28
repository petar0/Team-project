"""Offline evaluation: hide some ratings of every user and try to recommend them.

It works for every class that follows the Recommender contract, so the algorithms
of the team can be compared on the same split. The command line program is
scripts/evaluate_recommenders.py, the method is explained in
docs/RECOMMENDATION_EVALUATION_REPORT.md.
"""

from collections import Counter
from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass
from math import log2
from time import perf_counter

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ExternalRating, Title
from app.recommenders.base import Recommendation, Recommender, UserProfile

# A hidden title counts as a hit when the user gave it at least this score. 8 is 4 of 5
# stars in MovieLens. Set before the first evaluation with real data.
RELEVANT_FROM = 8
# Splitting fewer ratings leaves too little to learn from.
MIN_RATINGS = 5

# Below these sizes the averages mostly show chance.
MIN_USERS_FOR_CONCLUSIONS = 100
MIN_TITLES_FOR_CONCLUSIONS = 500


def load_interactions(db: Session) -> pd.DataFrame:
    """Ratings from public datasets: user, imdb_id, score and rated_at.

    Ratings from our own users are left out. They are already part of
    popularity_score, so the baseline would know the hidden ratings.
    """
    rows = db.execute(
        select(
            ExternalRating.source,
            ExternalRating.external_user_id,
            Title.imdb_id,
            ExternalRating.score,
            ExternalRating.rated_at,
        )
        .join(Title, Title.id == ExternalRating.title_id)
        .order_by(ExternalRating.source, ExternalRating.external_user_id, Title.imdb_id)
    )
    ratings = pd.DataFrame(
        [(f"{source}:{user}", imdb_id, score, when) for source, user, imdb_id, score, when in rows],
        columns=["user", "imdb_id", "score", "rated_at"],
    )
    ratings["rated_at"] = pd.to_datetime(ratings["rated_at"], utc=True)
    return ratings


def split_ratings(
    ratings: pd.DataFrame, test_share: float = 0.2, seed: int = 42
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Hide the newest ratings of every user.

    The algorithm sees only what the user rated earlier, as in real use. Ratings
    from the same moment, or without a time, are taken in random order. Users with
    fewer than MIN_RATINGS ratings are left out.
    """
    count = ratings.groupby("user")["imdb_id"].transform("size")
    shuffled = ratings[count >= MIN_RATINGS].sample(frac=1, random_state=seed)
    ordered = shuffled.sort_values("rated_at", kind="stable", na_position="first")
    users = ordered.groupby("user")
    hidden = (users["imdb_id"].transform("size") * test_share).round().clip(lower=1)
    is_test = users.cumcount(ascending=False) < hidden
    return ordered[~is_test], ordered[is_test]


# --- Measures for one user. `found` is the ranked list, `relevant` the hidden liked titles.


def precision_at(k: int, found: Sequence[str], relevant: Collection[str]) -> float:
    """Which part of the k places holds a relevant title?"""
    return len(set(found[:k]) & set(relevant)) / k


def recall_at(k: int, found: Sequence[str], relevant: Collection[str]) -> float:
    """Which part of the relevant titles was found?"""
    return len(set(found[:k]) & set(relevant)) / len(relevant)


def f1(precision: float, recall: float) -> float:
    """Harmonic mean: high only when both are high."""
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def ndcg_at(k: int, found: Sequence[str], relevant: Collection[str]) -> float:
    """Like precision, but a hit counts more near the top. 1 is the best possible order."""
    gain = sum(1 / log2(place + 2) for place, title in enumerate(found[:k]) if title in relevant)
    best = sum(1 / log2(place + 2) for place in range(min(k, len(relevant))))
    return gain / best


# --- Algorithms to compare with


class PopularityBaseline:
    """The same ranking for everybody, behind the Recommender contract."""

    def __init__(self, ranking: Iterable[str]) -> None:
        self._ranking = list(ranking)

    def recommend_for_user(self, profile: UserProfile, limit: int) -> list[Recommendation]:
        return self.similar_titles("", limit)

    def similar_titles(self, imdb_id: str, limit: int) -> list[Recommendation]:
        return [
            Recommendation(title, 1 / place, "Popular with everyone")
            for place, title in enumerate(self._ranking[:limit], 1)
        ]


def popular_on_imdb(catalogue: pd.DataFrame) -> list[str]:
    """What /recommendations/popular shows: load_catalogue() already has this order.

    It uses votes of millions of IMDb users until today. It contains no MovieLens rating,
    but it knows more than anybody could know when the MovieLens users rated.
    """
    return catalogue.loc[catalogue["vote_count"] > 0, "imdb_id"].tolist()


def popular_in_training(train: pd.DataFrame, percentile: float = 0.75) -> list[str]:
    """The formula of app/services/popularity.py, calculated only from training ratings."""
    titles = train.groupby("imdb_id")["score"].agg(votes="size", average="mean")
    average, needed = titles["average"].mean(), max(titles["votes"].quantile(percentile), 1)
    titles["popularity"] = (titles["votes"] * titles["average"] + needed * average) / (
        titles["votes"] + needed
    )
    # The id decides between equal titles, so the result is always the same.
    order = titles.reset_index().sort_values(["popularity", "imdb_id"], ascending=[False, True])
    return order["imdb_id"].tolist()


def most_rated_in_training(train: pd.DataFrame) -> list[str]:
    """Titles with the most training ratings, good or bad. Simple, and hard to beat."""
    votes = train.groupby("imdb_id").size().rename("votes").reset_index()
    return votes.sort_values(["votes", "imdb_id"], ascending=[False, True])["imdb_id"].tolist()


class WithFallback:
    """Fills short lists as app/services/recommendations.py does: with popular titles of the
    chosen genres, then with other popular titles. Titles can appear twice, the evaluation
    removes them."""

    def __init__(
        self, recommender: Recommender, popular: list[str], catalogue: pd.DataFrame
    ) -> None:
        self._recommender = recommender
        self._popular = popular
        self._genres = dict(
            zip(catalogue["imdb_id"], catalogue["genres"].map(set).tolist(), strict=True)
        )

    def recommend_for_user(self, profile: UserProfile, limit: int) -> list[Recommendation]:
        results = self._recommender.recommend_for_user(profile, limit)
        if len(results) >= limit:
            return results
        wanted = profile.preferred_genres
        in_genres = [title for title in self._popular if self._genres[title] & wanted]
        places = limit + len(results)
        for ranking in (in_genres[:places], self._popular[:places]):
            results += PopularityBaseline(ranking).recommend_for_user(profile, places)
        return results

    def similar_titles(self, imdb_id: str, limit: int) -> list[Recommendation]:
        return self._recommender.similar_titles(imdb_id, limit)


# --- What the algorithm may know about a user

# Gets the training ratings of one user, the oldest first.
ProfileBuilder = Callable[[int, pd.DataFrame], UserProfile]


def _scores(ratings: pd.DataFrame) -> dict[str, int]:
    return dict(zip(ratings["imdb_id"], ratings["score"].astype(int).tolist(), strict=True))


def all_ratings(number: int, ratings: pd.DataFrame) -> UserProfile:
    return UserProfile(user_id=number, ratings=_scores(ratings))


def first_ratings(count: int) -> ProfileBuilder:
    """A new user who has rated only a few titles so far."""
    return lambda number, ratings: UserProfile(number, _scores(ratings.head(count)))


def chosen_genres(catalogue: pd.DataFrame, count: int = 3) -> ProfileBuilder:
    """A new user who has only chosen genres.

    MovieLens users never chose any, so this is a SIMULATION: we take the genres that occur
    most often among the titles they liked in the training part.
    """
    genres_of = dict(zip(catalogue["imdb_id"], catalogue["genres"], strict=True))

    def build(number: int, ratings: pd.DataFrame) -> UserProfile:
        liked = ratings.loc[ratings["score"] >= RELEVANT_FROM, "imdb_id"]
        found = Counter(genre for imdb_id in liked for genre in genres_of.get(imdb_id, []))
        # Sorted by name first, so that equal counts always give the same genres.
        best = sorted(sorted(found), key=found.__getitem__, reverse=True)[:count]
        return UserProfile(number, preferred_genres=frozenset(best))

    return build


@dataclass(frozen=True)
class Evaluation:
    """Averages over all evaluated users, one row for each list length k."""

    users: int
    # columns: k, precision, recall, f1, ndcg, coverage, known
    table: pd.DataFrame
    milliseconds: float  # median time of one call
    per_user: pd.DataFrame  # columns: user, k, precision, recall, f1, ndcg


def evaluate(
    recommender: Recommender,
    train: pd.DataFrame,
    test: pd.DataFrame,
    catalogue_size: int,
    ks: Sequence[int] = (5, 10),
    profile_of: ProfileBuilder = all_ratings,
) -> Evaluation:
    """Recommend to every user from the training ratings and compare with the hidden ones.

    Users without a hidden relevant title are skipped, because recall and NDCG are
    not defined for them. This depends only on the split, so every algorithm is
    measured on the same users.

    Titles of the training part never count as recommendations, also when profile_of
    shows only some of them to the algorithm. So all tests have the same candidates.
    """
    relevant_test = test[test["score"] >= RELEVANT_FROM]
    relevant = relevant_test.groupby("user")["imdb_id"].agg(set).to_dict()
    known = train[train["user"].isin(relevant)]
    votes = train["imdb_id"].value_counts().to_dict()

    rows: list[dict] = []
    times: list[float] = []
    shown: dict[int, Counter[str]] = {k: Counter() for k in ks}
    for number, (user, ratings) in enumerate(known.groupby("user", sort=True)):
        seen = set(ratings["imdb_id"])
        profile = profile_of(number, ratings)

        # The same call and the same removal of seen titles as in
        # app/services/recommendations.py.
        started = perf_counter()
        results = recommender.recommend_for_user(profile, max(ks) + len(seen))
        times.append(perf_counter() - started)
        ranked = dict.fromkeys(item.imdb_id for item in results if item.imdb_id not in seen)
        found = list(ranked)[: max(ks)]

        for k in ks:
            precision = precision_at(k, found, relevant[user])
            recall = recall_at(k, found, relevant[user])
            rows.append(
                {
                    "user": user,
                    "k": k,
                    "precision": precision,
                    "recall": recall,
                    "f1": f1(precision, recall),
                    "ndcg": ndcg_at(k, found, relevant[user]),
                }
            )
            shown[k].update(found[:k])

    if not rows:
        raise ValueError(
            f"No user has {MIN_RATINGS} ratings and a hidden score of {RELEVANT_FROM} or more"
        )
    per_user = pd.DataFrame(rows)
    table = per_user.drop(columns="user").groupby("k", as_index=False).mean()
    table["coverage"] = [len(shown[k]) / catalogue_size for k in table["k"]]
    # How well known are the recommended titles? The median number of training ratings.
    table["known"] = [
        float(np.median([votes.get(title, 0) for title in shown[k].elements()] or [0]))
        for k in table["k"]
    ]
    return Evaluation(len(times), table, float(np.median(times)) * 1000, per_user)


def taste_at_equal_popularity(
    recommender: Recommender,
    train: pd.DataFrame,
    test: pd.DataFrame,
    catalogue: Sequence[str],
    seed: int = 42,
    pairs: int = 20,
) -> tuple[float, float]:
    """Does the algorithm know the taste of a user, apart from what is popular?

    Every hidden liked title is compared with unseen titles that have the same number of
    training ratings. The result says how often the liked title gets the higher score:
    0.5 is guessing and 1 is perfect. Popularity alone can hardly help here. Returns the
    average over the users and half the width of its 95% interval.
    """
    random = np.random.default_rng(seed)
    votes = train["imdb_id"].value_counts().reindex(catalogue, fill_value=0)
    groups = votes.groupby(votes).groups
    order = votes.sort_values(kind="stable").index
    place = {imdb_id: number for number, imdb_id in enumerate(order)}
    hidden = test.groupby("user")["imdb_id"].agg(set).to_dict()
    liked = test[test["score"] >= RELEVANT_FROM].groupby("user")["imdb_id"].agg(list).to_dict()

    shares = []
    for number, (user, ratings) in enumerate(train[train["user"].isin(liked)].groupby("user")):
        known = set(ratings["imdb_id"]) | hidden[user]
        results = recommender.recommend_for_user(all_ratings(number, ratings), len(catalogue))
        scores = {item.imdb_id: item.score for item in results}
        wins = []
        for title in liked[user]:
            others = groups[votes[title]]
            if len(others) < 3 * pairs:
                # Very popular titles have a number of their own, so take the closest ones.
                near = place[title]
                others = order[max(near - 2 * pairs, 0) : near + 2 * pairs + 1]
            chosen = [
                other
                for other in random.choice(others, min(2 * pairs, len(others)), replace=False)
                if other not in known
            ][:pairs]
            for other in chosen:
                gap = scores.get(title, 0) - scores.get(other, 0)
                wins.append(0.5 if gap == 0 else float(gap > 0))
        if wins:
            shares.append(np.mean(wins))
    return float(np.mean(shares)), float(1.96 * np.std(shares, ddof=1) / len(shares) ** 0.5)


def precision_of_guessing(train: pd.DataFrame, test: pd.DataFrame, catalogue_size: int) -> float:
    """Average precision of random unseen titles, for the same users as in evaluate()."""
    relevant = test[test["score"] >= RELEVANT_FROM]["user"].value_counts()
    unseen = catalogue_size - train["user"].value_counts().reindex(relevant.index)
    return float((relevant / unseen).mean())


def difference(first: Evaluation, second: Evaluation, measure: str, k: int) -> tuple[float, float]:
    """Average of first - second over the users, and half the width of its 95% interval.

    Both algorithms had the same users, so the difference is calculated for each user.
    If the interval contains 0, the difference can be chance.
    """

    def values(result: Evaluation) -> pd.Series:
        rows = result.per_user[result.per_user["k"] == k]
        return rows.set_index("user")[measure]

    gap = values(first) - values(second)
    return float(gap.mean()), float(1.96 * gap.std(ddof=1) / len(gap) ** 0.5)


def why_not_conclusive(users: int, titles: int) -> list[str]:
    """Reasons why the numbers must not be used to compare algorithms. Empty when fine."""
    problems = []
    if users < MIN_USERS_FOR_CONCLUSIONS:
        problems.append(f"only {users} users, at least {MIN_USERS_FOR_CONCLUSIONS} are needed")
    if titles < MIN_TITLES_FOR_CONCLUSIONS:
        problems.append(f"only {titles} titles, at least {MIN_TITLES_FOR_CONCLUSIONS} are needed")
    return problems
