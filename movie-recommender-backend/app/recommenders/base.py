"""The contract between the API and the recommendation algorithms.

Write a class with these two methods, put it in this folder and set
RECOMMENDER=app.recommenders.<file>:<Class> in .env. Nothing else changes.

Rules:
- Titles are always identified by imdb_id, the same id as in the CSV files.
- The class is created once, when the API starts, without arguments. Load files
  and train models in __init__, so that each request stays fast.
- Several requests can call one object at the same time. Do not change its
  attributes in the methods below.
- Return the best results first. An empty list is fine: the API then fills the
  answer with popular titles.
"""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class UserProfile:
    """Everything the API knows about the taste of one user."""

    user_id: int
    ratings: dict[str, int] = field(default_factory=dict)  # imdb_id -> score 1 to 10
    favorites: frozenset[str] = frozenset()  # imdb_id
    preferred_genres: frozenset[str] = frozenset()  # genre names


@dataclass(frozen=True)
class Recommendation:
    imdb_id: str
    score: float  # higher is better, any scale
    reason: str  # short text shown to the user


class Recommender(Protocol):
    def recommend_for_user(self, profile: UserProfile, limit: int) -> list[Recommendation]:
        """Titles for this user. Titles the user already rated are removed by the API."""
        ...

    def similar_titles(self, imdb_id: str, limit: int) -> list[Recommendation]:
        """Titles that resemble the given one."""
        ...
