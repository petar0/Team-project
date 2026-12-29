"""Content-based filtering: recommends titles whose metadata resembles what a user likes.

Switch it on with RECOMMENDER=app.recommenders.content_based:ContentBasedRecommender
in .env. The algorithm is explained in docs/CONTENT_BASED_TECHNICAL_REPORT.md.

- ContentModel is the algorithm, for one fixed catalogue.
- ContentBasedRecommender is what the API uses: it keeps a model of the database up to date.
"""

import logging
from collections.abc import Callable, Collection, Mapping
from contextlib import AbstractContextManager
from threading import Lock, Thread
from time import monotonic, perf_counter

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.recommenders.base import Recommendation, UserProfile
from app.recommenders.catalogue import catalogue_version, load_catalogue
from app.recommenders.content_features import WEIGHTS, FeatureSpace

logger = logging.getLogger("uvicorn.error")

# Scores from 1 to 10. Between these two an opinion is neutral and teaches nothing.
LIKED_FROM = 7
DISLIKED_TO = 4

# The three parts of the user vector (Rocchio's formula).
GENRES_PART = 0.5  # chosen genres: a clear wish, but a rough one
LIKED_PART = 1.0  # titles the user liked: the best evidence
DISLIKED_PART = 0.25  # one bad movie says little about all movies that resemble it

# Only the main cast counts. In a long list every shared actor would count less.
MAX_ACTORS = 10

# How often to look for changes in the catalogue, at most.
REFRESH_SECONDS = 60


def opinion(score: int) -> float:
    """From -1 for a score of 1 to +1 for a score of 10. Neutral scores give 0."""
    if DISLIKED_TO < score < LIKED_FROM:
        return 0.0
    return (score - 5.5) / 4.5


class ContentModel:
    """One row of features for each title of a catalogue. It is never changed after
    __init__, so any number of requests can use it at the same time."""

    def __init__(self, catalogue: pd.DataFrame, weights: Mapping[str, float] = WEIGHTS) -> None:
        """Vectorize a table with the columns described in load_catalogue()."""
        titles = catalogue.drop_duplicates("imdb_id", ignore_index=True)
        # Done here, so that a reason never names an actor who did not count.
        titles["actors"] = [cast[:MAX_ACTORS] for cast in titles["actors"]]
        self._space = FeatureSpace(titles, weights)
        self._ids = titles["imdb_id"].tolist()
        self._names = titles["name"].tolist()
        self._lists = {
            column: titles[column].tolist()
            for column in ("genres", "directors", "actors", "writers")
        }
        self._row_of = {imdb_id: row for row, imdb_id in enumerate(self._ids)}

    @property
    def shape(self) -> tuple[int, int]:
        """Number of titles and of features."""
        return self._space.matrix.shape

    def similar_titles(self, imdb_id: str, limit: int) -> list[Recommendation]:
        row = self._row_of.get(imdb_id)
        if row is None:
            return []  # the API then compares genres in the database
        scores = self._space.similarity(self._space.matrix[row].toarray()[0])
        return [
            Recommendation(self._ids[other], float(scores[other]), self._shared(row, other))
            for other in self._best(scores, {row}, limit)
        ]

    def recommend_for_user(self, profile: UserProfile, limit: int) -> list[Recommendation]:
        """Compare the taste of the user with every title.

        Returns nothing as long as the user has not liked a title. The API then shows
        popular titles, first from the chosen genres. For new users this works much better
        than comparing genres, because thousands of titles have the same ones.
        """
        opinions = self._opinions(profile)
        liked = {row: value for row, value in opinions.items() if value > 0}
        if not liked:
            return []
        disliked = {row: -value for row, value in opinions.items() if value < 0}

        by_genres = GENRES_PART * self._space.encode_genres(profile.preferred_genres)
        by_liked = LIKED_PART * self._average(liked)
        taste = by_genres + by_liked - DISLIKED_PART * self._average(disliked)
        scores = self._space.similarity(taste)

        best = self._best(scores, opinions.keys(), limit)
        reasons = self._reasons(best, profile, by_genres, by_liked, liked)
        return [
            Recommendation(self._ids[row], float(scores[row]), reason)
            for row, reason in zip(best, reasons, strict=True)
        ]

    def _opinions(self, profile: UserProfile) -> dict[int, float]:
        """Row of every title the user knows, with an opinion from -1 to +1.

        A favourite counts like a score of 10. When a title is a favourite and also
        has a rating, the rating counts, because it is more exact.
        """
        known = dict.fromkeys(sorted(profile.favorites), 1.0)
        known |= {imdb_id: opinion(score) for imdb_id, score in profile.ratings.items()}
        return {
            self._row_of[imdb_id]: value
            for imdb_id, value in known.items()
            if imdb_id in self._row_of
        }

    def _average(self, weights: dict[int, float]) -> np.ndarray:
        """Weighted average of the vectors of some titles."""
        if not weights:
            return np.zeros(self._space.matrix.shape[1], dtype=np.float32)
        values = np.fromiter(weights.values(), dtype=np.float32)
        return self._space.matrix[list(weights)].T @ values / values.sum()

    @staticmethod
    def _best(scores: np.ndarray, skip: Collection[int], limit: int) -> list[int]:
        """Rows with the highest scores above 0.

        The catalogue starts with the most popular title and the sort is stable, so
        the more popular of two equal titles comes first.
        """
        scores = scores.copy()
        scores[list(skip)] = 0
        rows = np.flatnonzero(scores > 0)
        if len(rows) > limit:
            # Sorting is slow, so first drop everything below the last place.
            last = np.partition(scores[rows], -limit)[-limit]
            rows = rows[scores[rows] >= last]
        return rows[np.argsort(-scores[rows], kind="stable")][:limit].tolist()

    def _shared(self, row: int, other: int) -> str:
        """What two titles have in common, the most telling thing first."""

        def common(column: str) -> list[str]:
            theirs = set(self._lists[column][other])
            return [value for value in self._lists[column][row] if value in theirs]

        for column, text in (
            ("directors", "Same director:"),
            ("actors", "Also stars"),
            ("writers", "Same writer:"),
        ):
            if people := common(column):
                # "nm0634240 Christopher Nolan" without the id
                return f"{text} {', '.join(person.split(' ', 1)[1] for person in people[:2])}"
        if genres := common("genres"):
            return f"Shares genres: {', '.join(genres)}"
        return "Similar name or story"

    def _reasons(
        self,
        rows: list[int],
        profile: UserProfile,
        by_genres: np.ndarray,
        by_liked: np.ndarray,
        liked: dict[int, float],
    ) -> list[str]:
        """Name the part of the taste that added more to the score of each title.

        Only the content counts here. "Both are movies" would be a strange reason.
        """
        if not rows:
            return []
        content = self._space.content
        found = self._space.matrix[rows][:, content]
        because_liked = found @ by_liked[content] >= found @ by_genres[content]
        similarity = (found @ self._space.matrix[list(liked)][:, content].T).toarray()
        strongest = np.argmax(similarity * np.fromiter(liked.values(), np.float32), axis=1)
        closest = np.array(list(liked))[strongest]
        wanted = {name.casefold() for name in profile.preferred_genres}

        reasons = []
        for index, row in enumerate(rows):
            if because_liked[index]:
                reasons.append(f"Because you liked {self._names[closest[index]]}")
            else:
                genres = [name for name in self._lists["genres"][row] if name.casefold() in wanted]
                reasons.append(f"Matches your genres: {', '.join(genres)}")
        return reasons


class ContentBasedRecommender:
    """The model of the current database. The registry creates it once, when the API starts.

    When the catalogue changes, a thread in the background builds a new model and
    replaces the old one in a single step. Requests do not wait for it, and each request
    uses one model from beginning to end.
    """

    def __init__(
        self, open_session: Callable[[], AbstractContextManager[Session]] = SessionLocal
    ) -> None:
        self._open_session = open_session
        self._lock = Lock()  # one refresh at a time
        self._version: tuple | None = None
        self._model: ContentModel
        self.refresh()

    def similar_titles(self, imdb_id: str, limit: int) -> list[Recommendation]:
        return self._current_model().similar_titles(imdb_id, limit)

    def recommend_for_user(self, profile: UserProfile, limit: int) -> list[Recommendation]:
        return self._current_model().recommend_for_user(profile, limit)

    def refresh(self) -> bool:
        """Build a new model if the catalogue has changed. Returns True if it has."""
        with self._lock:
            started = perf_counter()
            with self._open_session() as db:
                # The version is read first. If the catalogue changes before it is loaded,
                # the next check finds another version and builds again.
                version = catalogue_version(db)
                self._checked_at = monotonic()
                if version == self._version:
                    return False
                catalogue = load_catalogue(db)
            self._model = ContentModel(catalogue)
            self._version = version
            logger.info(
                "Content-based model: %d titles, %d features, %.1f s",
                *self._model.shape,
                perf_counter() - started,
            )
            return True

    def _current_model(self) -> ContentModel:
        if monotonic() - self._checked_at >= REFRESH_SECONDS:
            self._checked_at = monotonic()
            Thread(target=self._refresh_in_background, daemon=True).start()
        return self._model

    def _refresh_in_background(self) -> None:
        try:
            self.refresh()
        except Exception:
            logger.exception("Could not refresh the content-based model, keeping the old one")
