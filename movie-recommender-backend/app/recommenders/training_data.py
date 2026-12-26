"""Ratings for training: MovieLens and our own users together.

Example: ratings = load_training_ratings()
"""

from typing import NamedTuple

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import ExternalRating, Rating, Title


class TrainingRating(NamedTuple):
    user_key: str  # "app:12" or "movielens:12", so equal numbers never mix
    imdb_id: str
    score: int


def load_training_ratings() -> list[TrainingRating]:
    with SessionLocal() as db:
        external = db.execute(
            select(
                ExternalRating.source,
                ExternalRating.external_user_id,
                Title.imdb_id,
                ExternalRating.score,
            ).join(Title, Title.id == ExternalRating.title_id)
        )
        rows = [
            TrainingRating(f"{source}:{user}", imdb, score)
            for source, user, imdb, score in external
        ]
        own = db.execute(
            select(Rating.user_id, Title.imdb_id, Rating.score).join(
                Title, Title.id == Rating.title_id
            )
        )
        rows += [TrainingRating(f"app:{user}", imdb, score) for user, imdb, score in own]
        return rows
