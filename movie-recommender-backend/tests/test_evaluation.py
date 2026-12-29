import sys
from contextlib import nullcontext
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn import metrics
from sqlalchemy import select

from app.models import Title
from app.recommenders.base import Recommendation, UserProfile
from app.recommenders.catalogue import load_catalogue
from app.recommenders.content_based import ContentModel
from app.recommenders.evaluation import (
    PopularityBaseline,
    WithFallback,
    chosen_genres,
    difference,
    evaluate,
    f1,
    first_ratings,
    load_interactions,
    most_rated_in_training,
    ndcg_at,
    popular_in_training,
    popular_on_imdb,
    precision_at,
    precision_of_guessing,
    recall_at,
    split_ratings,
    taste_at_equal_popularity,
    why_not_conclusive,
)
from app.services import recommendations
from app.services.popularity import refresh_popularity
from scripts import evaluate_recommenders
from scripts.import_csv import run_import
from tests.test_content_based import catalogue


def ratings(rows: list[tuple]) -> pd.DataFrame:
    table = pd.DataFrame(rows, columns=["user", "imdb_id", "score", "rated_at"])
    table["rated_at"] = pd.to_datetime(table["rated_at"], utc=True)
    return table


def test_measures_by_hand():
    found, relevant = ["a", "x", "b", "y", "z"], {"a", "b", "c", "d"}
    assert precision_at(5, found, relevant) == 2 / 5
    assert recall_at(5, found, relevant) == 2 / 4
    assert f1(2 / 5, 2 / 4) == pytest.approx(4 / 9)
    # Hits at places 1 and 3, best would be places 1 to 4.
    assert ndcg_at(5, found, relevant) == pytest.approx(1.5 / (1 + 0.63093 + 0.5 + 0.43068), 1e-4)


def test_measures_at_the_limits():
    assert ndcg_at(5, ["a", "b"], {"a", "b"}) == 1
    assert precision_at(5, ["a"], {"a"}) == 1 / 5  # a short list wastes places
    assert [f1(0, 0), ndcg_at(5, [], {"a"}), recall_at(5, [], {"a"})] == [0, 0, 0]


def test_measures_agree_with_scikit_learn():
    random = np.random.default_rng(7)
    titles = [f"t{number}" for number in range(30)]
    for _ in range(200):
        found = random.permutation(titles).tolist()
        relevant = set(random.choice(titles, random.integers(1, 15), replace=False))
        truth = [title in relevant for title in found]
        for k in (5, 10):
            shown = [place < k for place in range(len(found))]
            scores = [-place for place in range(len(found))]
            precision, recall = precision_at(k, found, relevant), recall_at(k, found, relevant)
            assert precision == pytest.approx(metrics.precision_score(truth, shown))
            assert recall == pytest.approx(metrics.recall_score(truth, shown))
            assert f1(precision, recall) == pytest.approx(metrics.f1_score(truth, shown))
            expected = metrics.ndcg_score([truth], [scores], k=k)
            assert ndcg_at(k, found, relevant) == pytest.approx(expected)


def test_split_hides_the_newest_ratings():
    table = ratings([("u", f"t{day}", 8, f"2020-01-{day:02}") for day in range(1, 11)])
    train, test = split_ratings(table.sample(frac=1, random_state=1), test_share=0.2)
    assert set(test["imdb_id"]) == {"t9", "t10"}
    assert len(train) == 8 and not set(train["imdb_id"]) & set(test["imdb_id"])


def test_split_without_times_is_random_but_repeatable():
    table = ratings([(user, f"t{n}", 8, None) for user in "ab" for n in range(20)])
    first, again, other = (split_ratings(table, seed=seed)[1] for seed in (1, 1, 2))
    assert first.equals(again) and not first.equals(other)
    assert first.groupby("user").size().tolist() == [4, 4]


def test_split_leaves_out_users_with_few_ratings():
    table = ratings([("few", f"t{n}", 8, None) for n in range(4)])
    train, test = split_ratings(table)
    assert train.empty and test.empty


@pytest.fixture
def two_tastes() -> tuple[pd.DataFrame, pd.DataFrame]:
    """20 crime and 20 comedy titles, and users who like only one of the two genres."""
    titles = {f"crime{n}": {"genres": ["Crime"]} for n in range(20)}
    titles |= {f"comedy{n}": {"genres": ["Comedy"]} for n in range(20)}
    rows = []
    for number in range(10):
        liked, other = ("crime", "comedy") if number % 2 else ("comedy", "crime")
        for n in range(10):
            rows.append((f"u{number}", f"{liked}{(number + n) % 20}", 9, f"2020-01-{n + 1:02}"))
            rows.append((f"u{number}", f"{other}{(number + n) % 20}", 2, f"2020-01-{n + 1:02}"))
    return catalogue(**titles), ratings(rows)


def test_content_beats_popularity_when_taste_follows_content(two_tastes):
    titles, table = two_tastes
    train, test = split_ratings(table)
    content = evaluate(ContentModel(titles), train, test, len(titles))
    popular = evaluate(PopularityBaseline(popular_in_training(train)), train, test, len(titles))
    assert content.users == popular.users == 10
    assert (content.table["ndcg"] > popular.table["ndcg"]).all()
    assert content.table["k"].tolist() == [5, 10]
    assert content.table["coverage"].between(0, 1).all()


class Oracle:
    """Repeats itself and returns seen titles; the evaluation has to remove both."""

    def __init__(self, titles: list[str]) -> None:
        self._titles = titles

    def recommend_for_user(self, profile, limit):
        self.profile = profile
        seen = list(profile.ratings)
        return [Recommendation(title, 1, "") for title in seen + self._titles + self._titles]


def test_evaluation_removes_seen_titles_and_hides_the_answers():
    table = ratings([("u", f"t{day}", 8, f"2020-01-{day:02}") for day in range(1, 11)])
    train, test = split_ratings(table)
    oracle = Oracle(["t9", "t10"])
    result = evaluate(oracle, train, test, 10)
    assert result.table["ndcg"].tolist() == [1, 1]
    assert result.table["precision"].tolist() == [2 / 5, 2 / 10]
    assert not {"t9", "t10"} & set(oracle.profile.ratings)


def test_coverage_counts_different_titles_of_all_users():
    rows = [(user, f"t{day}", 8, f"2020-01-{day:02}") for user in "ab" for day in range(1, 11)]
    train, test = split_ratings(ratings(rows))
    # Both users see the same two new titles of a catalogue with 20.
    result = evaluate(Oracle(["t9", "t10"]), train, test, catalogue_size=20)
    assert result.users == 2
    assert result.table["coverage"].tolist() == [2 / 20, 2 / 20]


def test_users_without_a_relevant_hidden_title_are_skipped():
    table = ratings([("u", f"t{n}", 3, None) for n in range(10)])
    train, test = split_ratings(table)
    with pytest.raises(ValueError, match="No user"):
        evaluate(Oracle([]), train, test, 10)


def test_popularity_of_the_training_uses_the_formula_of_the_application(db):
    """The same ratings as averages in the titles table have to give the same order."""
    random = np.random.default_rng(3)
    rows = [
        (user, f"tt{n:07}", int(random.integers(1, 11)), None)
        for user in range(40)
        for n in random.choice(np.arange(1, 31), random.integers(3, 20), replace=False)
    ]
    train = ratings(rows)
    for imdb_id, group in train.groupby("imdb_id"):
        title = Title(imdb_id=imdb_id, title_type="movie", name="x")
        title.external_rating, title.external_votes = group["score"].mean(), len(group)
        db.add(title)
    refresh_popularity(db)
    order = select(Title.imdb_id).order_by(Title.popularity_score.desc(), Title.imdb_id)
    assert popular_in_training(train) == db.scalars(order).all()


def test_most_rated_in_training():
    train = ratings([("a", "x", 1, None), ("b", "x", 1, None), ("a", "z", 9, None)])
    assert most_rated_in_training(train) == ["x", "z"]


def test_new_user_profiles():
    table = ratings([("u", f"t{day}", 8, f"2020-01-{day:02}") for day in range(1, 7)])
    assert first_ratings(2)(1, table).ratings == {"t1": 8, "t2": 8}
    assert first_ratings(0)(1, table).ratings == {}
    titles = catalogue(
        t1={"genres": ["Drama", "Crime"]}, t2={"genres": ["Drama"]}, t3={"genres": ["Action"]}
    )
    profile = chosen_genres(titles, count=2)(1, table)
    assert profile.preferred_genres == {"Drama", "Action"}  # one Action, one Crime: by name
    assert profile.ratings == {}


def test_titles_of_the_training_are_never_candidates():
    """Also when the algorithm sees only a part of them, as with new users."""
    table = ratings([("u", f"t{day}", 8, f"2020-01-{day:02}") for day in range(1, 11)])
    train, test = split_ratings(table)
    everything = Oracle([f"t{n}" for n in range(1, 11)])
    result = evaluate(everything, train, test, 10, profile_of=first_ratings(1))
    assert len(everything.profile.ratings) == 1
    assert result.table["ndcg"].tolist() == [1, 1]


def test_short_lists_are_filled_as_in_the_application(two_tastes):
    titles, _ = two_tastes
    app = WithFallback(ContentModel(titles), ["crime1", "comedy1"], titles)
    found = app.recommend_for_user(UserProfile(1, preferred_genres=frozenset({"Comedy"})), 5)
    assert [item.imdb_id for item in found][:3] == ["comedy1", "crime1", "comedy1"]


def test_difference_belongs_to_the_same_users(two_tastes):
    titles, table = two_tastes
    train, test = split_ratings(table)
    content = evaluate(ContentModel(titles), train, test, len(titles))
    popular = PopularityBaseline(popular_in_training(train))
    other = evaluate(popular, train, test, len(titles))
    gap, half = difference(content, other, "ndcg", 10)
    expected = content.table["ndcg"].iloc[1] - other.table["ndcg"].iloc[1]
    assert gap == pytest.approx(expected)
    assert half > 0
    assert difference(content, content, "ndcg", 10) == (0, 0)


def test_taste_at_equal_popularity(two_tastes):
    titles, table = two_tastes
    train, test = split_ratings(table)
    names = titles["imdb_id"].tolist()
    content, _ = taste_at_equal_popularity(ContentModel(titles), train, test, names)
    same_for_all, _ = taste_at_equal_popularity(PopularityBaseline([]), train, test, names)
    assert content > 0.7
    assert same_for_all == 0.5  # no scores at all is guessing


def test_precision_of_guessing():
    train = ratings([("a", "x", 9, None), ("b", "x", 9, None), ("b", "y", 9, None)])
    test = ratings([("a", "y", 9, None), ("a", "z", 8, None), ("b", "z", 7, None)])
    # Only a has something relevant: 2 of the 4 titles that a has not seen, of 5 in total.
    assert precision_of_guessing(train, test, 5) == 0.5


def test_small_data_is_reported():
    assert len(why_not_conclusive(users=12, titles=21)) == 2
    assert why_not_conclusive(users=600, titles=9000) == []


def test_baseline_is_the_existing_popularity(db):
    run_import(db, Path("data/sample"))
    expected = [item.title.imdb_id for item in recommendations.popular(db, 10)]
    results = PopularityBaseline(popular_on_imdb(load_catalogue(db))).similar_titles("", 10)
    assert [item.imdb_id for item in results] == expected


def test_own_users_are_not_evaluated(client, db, user, titles):
    client.post("/ratings", json={"title_id": titles["famous"].id, "score": 9}, headers=user)
    assert load_interactions(db).empty


def run_script(db, monkeypatch, folder: Path, *options: str) -> int:
    monkeypatch.setattr(evaluate_recommenders, "SessionLocal", lambda: nullcontext(db))
    monkeypatch.setattr(sys, "argv", ["evaluate_recommenders", "--output", str(folder), *options])
    return evaluate_recommenders.main()


def test_script_writes_a_report_with_a_warning_for_sample_data(db, monkeypatch, tmp_path):
    run_import(db, Path("data/sample"))
    assert run_script(db, monkeypatch, tmp_path) == 0
    table = pd.read_csv(tmp_path / "results.csv")
    assert set(table["algorithm"]) == set(evaluate_recommenders.ALGORITHMS)
    assert "must not be used" in (tmp_path / "report.md").read_text(encoding="utf-8")
    for name in ("results.png", "cold_start.png"):
        assert (tmp_path / name).read_bytes().startswith(b"\x89PNG")
    # The split is saved, so that every algorithm of the team can use exactly this one.
    train, test, candidates = (
        pd.read_csv(tmp_path / "split" / f"{name}.csv") for name in ("train", "test", "candidates")
    )
    pairs = [set(zip(part["user"], part["imdb_id"], strict=True)) for part in (train, test)]
    assert pairs[0] and pairs[1] and not pairs[0] & pairs[1]
    assert set(test["imdb_id"]) <= set(candidates["imdb_id"])


def test_validation_never_uses_the_test_part(db, monkeypatch, tmp_path):
    run_import(db, Path("data/sample"))
    assert run_script(db, monkeypatch, tmp_path / "final") == 0
    assert run_script(db, monkeypatch, tmp_path / "tuning", "--validation") == 0

    def rated(folder: str, part: str) -> set:
        table = pd.read_csv(tmp_path / folder / "split" / f"{part}.csv")
        return set(zip(table["user"], table["imdb_id"], strict=True))

    hidden = rated("final", "test")
    assert not hidden & (rated("tuning", "train") | rated("tuning", "test"))
    assert rated("tuning", "train") | rated("tuning", "test") <= rated("final", "train")
    assert "VALIDATION part" in (tmp_path / "tuning" / "report.md").read_text(encoding="utf-8")


def test_script_without_ratings_explains_what_is_missing(db, monkeypatch, tmp_path, capsys):
    assert run_script(db, monkeypatch, tmp_path) == 1
    assert "Import the ratings first" in capsys.readouterr().err
