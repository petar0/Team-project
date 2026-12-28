"""Is the mathematics right? A second implementation, written from the formulas in the
report with plain Python and without NumPy or scikit-learn, has to agree with the model."""

import re
import unicodedata
from collections import Counter
from math import log, sqrt
from pathlib import Path

import pytest
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from app.recommenders.base import UserProfile
from app.recommenders.catalogue import load_catalogue
from app.recommenders.content_based import ContentModel
from scripts.import_csv import run_import
from tests.test_content_based import catalogue

WEIGHTS = {
    "genres": 0.05,
    "overview": 0.20,
    "actors": 0.30,
    "directors": 0.15,
    "writers": 0.15,
    "name": 0.05,
    "title_type": 0.05,
    "start_year": 0.05,
}


def words(text) -> list[str]:
    if not isinstance(text, str):
        return []
    plain = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(letter for letter in plain if not unicodedata.combining(letter))
    return [word for word in re.findall(r"\b\w\w+\b", plain) if word not in ENGLISH_STOP_WORDS]


def tfidf(documents: list[list[str]]) -> list[dict[str, float]]:
    n = len(documents)
    df = Counter(term for document in documents for term in set(document))
    return [
        {term: tf * (log((1 + n) / (1 + df[term])) + 1) for term, tf in Counter(document).items()}
        for document in documents
    ]


def decades(year) -> dict[int, float]:
    if year is None or year != year:  # NaN is the only value that differs from itself
        return {}
    start, part = int(year) // 10 * 10, int(year) % 10 / 10
    return {start: 1 - part, start + 10: part}


def cosine(x: dict, y: dict) -> float:
    lengths = sqrt(sum(v * v for v in x.values())) * sqrt(sum(v * v for v in y.values()))
    return sum(value * y.get(key, 0) for key, value in x.items()) / lengths if lengths else 0.0


class Reference:
    def __init__(self, table) -> None:
        rows = table.to_dict("records")
        self.row_of = {row["imdb_id"]: number for number, row in enumerate(rows)}
        self.blocks = {
            "genres": tfidf([row["genres"] for row in rows]),
            "overview": tfidf([words(row["overview"]) for row in rows]),
            "actors": tfidf([row["actors"][:10] for row in rows]),
            "directors": tfidf([row["directors"] for row in rows]),
            "writers": tfidf([row["writers"] for row in rows]),
            "name": tfidf([words(row["name"]) for row in rows]),
            "title_type": [{row["title_type"]: 1.0} for row in rows],
            "start_year": [decades(row["start_year"]) for row in rows],
        }
        self.genre_lists = [row["genres"] for row in rows]

    def parts(self, a: int, b: int) -> tuple[float, float]:
        """Similarity from the content and from type and year."""
        each = {k: w * cosine(self.blocks[k][a], self.blocks[k][b]) for k, w in WEIGHTS.items()}
        context = each["title_type"] + each["start_year"]
        return sum(each.values()) - context, context

    def similarity(self, a: int, b: int) -> float:
        content, context = self.parts(a, b)
        return content + context if content > 1e-9 else 0.0

    def genre_similarity(self, wanted: set[str], b: int) -> float:
        """An imaginary title that has only the chosen genres, each of them once."""
        n = len(self.genre_lists)
        df = Counter(genre for genres in self.genre_lists for genre in genres)
        chosen = {genre: log((1 + n) / (1 + df[genre])) + 1 for genre in wanted if genre in df}
        return WEIGHTS["genres"] * cosine(chosen, self.blocks["genres"][b])

    def score(self, profile: UserProfile, b: int) -> float:
        """0.5 * genres + average of the liked - 0.25 * average of the disliked titles."""
        opinions = dict.fromkeys(profile.favorites, 1.0)
        for imdb_id, rating in profile.ratings.items():
            opinions[imdb_id] = 0.0 if rating in (5, 6) else (rating - 5.5) / 4.5
        if not any(value > 0 for value in opinions.values()):
            return 0.0
        content = 0.5 * self.genre_similarity(set(profile.preferred_genres), b)
        context = 0.0
        for sign, factor in ((1, 1.0), (-1, 0.25)):
            group = {i: abs(o) for i, o in opinions.items() if o * sign > 0}
            for imdb_id, weight in group.items():
                share = sign * factor * weight / sum(group.values())
                parts = self.parts(self.row_of[imdb_id], b)
                content += share * parts[0]
                context += share * parts[1]
        return content + context if content > 1e-6 else 0.0


@pytest.fixture
def sample(db):
    run_import(db, Path("data/sample"))
    return load_catalogue(db)


def test_every_pair_of_the_sample_has_the_similarity_of_the_formula(sample):
    model, reference = ContentModel(sample), Reference(sample)
    for imdb_id, row in reference.row_of.items():
        found = {item.imdb_id: item.score for item in model.similar_titles(imdb_id, 100)}
        for other, other_row in reference.row_of.items():
            if other != imdb_id:
                expected = reference.similarity(row, other_row)
                assert found.get(other, 0) == pytest.approx(expected, abs=1e-6), (imdb_id, other)


PROFILES = [
    UserProfile(1, {"tt0114709": 8}, preferred_genres=frozenset({"Comedy", "Sci-Fi"})),
    UserProfile(2, ratings={"tt0133093": 10}),
    UserProfile(3, ratings={"tt0068646": 10, "tt0133093": 7, "tt0108778": 2, "tt0109830": 5}),
    UserProfile(
        4,
        ratings={"tt0903747": 9, "tt0114709": 1, "tt0245429": 3},
        favorites=frozenset({"tt0114709", "tt0167260"}),
        preferred_genres=frozenset({"Drama", "Horror"}),
    ),
]


@pytest.mark.parametrize("profile", PROFILES, ids=lambda profile: f"profile{profile.user_id}")
def test_every_score_of_a_user_is_the_score_of_the_formula(sample, profile):
    reference = Reference(sample)
    results = ContentModel(sample).recommend_for_user(profile, 100)
    found = {item.imdb_id: item.score for item in results}
    known = set(profile.ratings) | profile.favorites
    assert found and not known & set(found)
    for imdb_id, row in reference.row_of.items():
        if imdb_id not in known:
            expected = max(reference.score(profile, row), 0)
            assert found.get(imdb_id, 0) == pytest.approx(expected, abs=1e-6), imdb_id


def test_similarity_is_symmetric_and_between_zero_and_one(sample):
    model = ContentModel(sample)
    found = {
        (a, item.imdb_id): item.score
        for a in sample["imdb_id"]
        for item in model.similar_titles(a, 100)
    }
    assert found
    for (a, b), score in found.items():
        assert 0 < score <= 1
        assert found[b, a] == pytest.approx(score, abs=1e-6)


def test_calculation_by_hand():
    """Small enough for a sheet of paper. Four titles, so n = 4.

    IDF:  Drama is in 3 titles, ln(5 / 4) + 1 = 1.22314
          Crime is in 1 title,  ln(5 / 2) + 1 = 1.91629
    a = Crime and Drama, b = Drama: cosine = 1.22314 / sqrt(1.91629² + 1.22314²) = 0.53804
    Year: 1995 = (0.5, 0.5) and 1990 = (1, 0): cosine = 0.5 / sqrt(0.5) = 0.70711
    similarity(a, b) = 0.05 * 0.53804 + 0.05 * 1 + 0.05 * 0.70711 = 0.11226
    """
    model = ContentModel(
        catalogue(
            a={"genres": ["Crime", "Drama"], "start_year": 1995},
            b={"genres": ["Drama"], "start_year": 1990},
            c={"genres": ["Drama"], "title_type": "series"},
            d={"genres": ["Comedy"]},
        )
    )
    scores = {item.imdb_id: item.score for item in model.similar_titles("a", 10)}
    assert scores == pytest.approx({"b": 0.11226, "c": 0.05 * 0.53804}, abs=1e-5)

    # The user liked a (10) and b (7), and disliked d (1), which has nothing in common with c.
    # c: (1 * 0.02690 + 1/3 * 0.05) / (4/3) - 0.25 * 0 = 0.03268
    user = UserProfile(1, ratings={"a": 10, "b": 7, "d": 1})
    scores = {item.imdb_id: item.score for item in model.recommend_for_user(user, 10)}
    assert scores == pytest.approx({"c": 0.03268}, abs=1e-5)


def test_order_does_not_depend_on_the_order_of_the_input(sample):
    first = ContentModel(sample).recommend_for_user(PROFILES[2], 10)
    ratings = dict(reversed(PROFILES[2].ratings.items()))
    second = ContentModel(sample).recommend_for_user(UserProfile(3, ratings), 10)
    assert [item.imdb_id for item in first] == [item.imdb_id for item in second]
    assert [item.score for item in first] == pytest.approx([item.score for item in second])
