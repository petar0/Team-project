"""Ratings. Every function takes the logged-in user, so nobody reaches another
person's ratings."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import ConflictError, NotFoundError
from app.models import Rating, Title, User
from app.schemas.common import PageQuery
from app.schemas.user_lists import RatingCreate
from app.services.paging import paginate
from app.services.popularity import refresh_popularity


def _lock_title(db: Session, title_id: int) -> None:
    """Make ratings of the same title wait for each other.

    Without it, two people rating at once could each miss the other's vote
    when the average is recalculated.
    """
    locked = db.scalar(select(Title.id).where(Title.id == title_id).with_for_update(key_share=True))
    if locked is None:
        raise NotFoundError(f"Title {title_id} does not exist")


def _save(db: Session, rating: Rating) -> Rating:
    refresh_popularity(db, rating.title_id)
    db.commit()
    db.refresh(rating)
    db.refresh(rating.title)
    return rating


def list_ratings(db: Session, user: User, paging: PageQuery) -> dict[str, Any]:
    query = (
        select(Rating)
        .where(Rating.user_id == user.id)
        .options(selectinload(Rating.title).selectinload(Title.genres))
        .order_by(Rating.updated_at.desc(), Rating.id.desc())
    )
    return paginate(db, query, paging)


def get_rating(db: Session, user: User, title_id: int) -> Rating:
    rating = db.scalar(select(Rating).where(Rating.user_id == user.id, Rating.title_id == title_id))
    if rating is None:
        raise NotFoundError("You have not rated this title")
    return rating


def create_rating(db: Session, user: User, data: RatingCreate) -> Rating:
    _lock_title(db, data.title_id)
    rating = Rating(user_id=user.id, title_id=data.title_id, score=data.score)
    db.add(rating)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("You already rated this title, use PUT to change it") from exc
    return _save(db, rating)


def update_rating(db: Session, user: User, title_id: int, score: int) -> Rating:
    _lock_title(db, title_id)
    rating = get_rating(db, user, title_id)
    rating.score = score
    return _save(db, rating)


def delete_rating(db: Session, user: User, title_id: int) -> None:
    _lock_title(db, title_id)
    db.delete(get_rating(db, user, title_id))
    refresh_popularity(db, title_id)
    db.commit()
