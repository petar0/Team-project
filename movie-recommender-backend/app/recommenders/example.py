"""A small working example of the Recommender contract.

It compares genres from titles.csv. Copy it as a starting point and replace the
scoring with a real algorithm.
"""

import csv

from app.core.config import get_settings
from app.recommenders.base import Recommendation, UserProfile


class GenreOverlapRecommender:
    def __init__(self) -> None:
        path = get_settings().import_dir / "titles.csv"
        with path.open(encoding="utf-8-sig", newline="") as file:
            self._genres = {
                row["imdb_id"]: frozenset(filter(None, row["genres"].split("|")))
                for row in csv.DictReader(file)
            }

    def recommend_for_user(self, profile: UserProfile, limit: int) -> list[Recommendation]:
        liked = {imdb_id for imdb_id, score in profile.ratings.items() if score >= 7}
        liked |= profile.favorites
        genres = set(profile.preferred_genres)
        for imdb_id in liked:
            genres |= self._genres.get(imdb_id, frozenset())
        return self._rank(frozenset(genres), liked, limit)

    def similar_titles(self, imdb_id: str, limit: int) -> list[Recommendation]:
        return self._rank(self._genres.get(imdb_id, frozenset()), {imdb_id}, limit)

    def _rank(self, genres: frozenset[str], skip: set[str], limit: int) -> list[Recommendation]:
        results = [
            Recommendation(
                imdb_id=imdb_id,
                score=len(genres & other) / len(genres | other),
                reason=f"Shares genres: {', '.join(sorted(genres & other))}",
            )
            for imdb_id, other in self._genres.items()
            if imdb_id not in skip and genres & other
        ]
        return sorted(results, key=lambda item: item.score, reverse=True)[:limit]
