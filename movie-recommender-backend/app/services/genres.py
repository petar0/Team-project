from collections.abc import Iterable, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError
from app.models import Genre


def list_genres(db: Session) -> Sequence[Genre]:
    return db.scalars(select(Genre).order_by(Genre.name)).all()


def get_genres_by_id(db: Session, genre_ids: Iterable[int]) -> list[Genre]:
    """Load genres and name the ids that do not exist."""
    wanted = set(genre_ids)
    # Compared in Python, so an id too large for PostgreSQL is simply unknown.
    found = [genre for genre in list_genres(db) if genre.id in wanted]
    unknown = wanted - {genre.id for genre in found}
    if unknown:
        raise BadRequestError(f"Unknown genre ids: {', '.join(map(str, sorted(unknown)))}")
    return found
