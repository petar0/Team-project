"""Watchlist and favourites work the same way, only the table differs."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import ConflictError, NotFoundError
from app.models import Favorite, Title, User, WatchlistItem
from app.schemas.common import PageQuery
from app.services.paging import paginate

ListModel = type[WatchlistItem] | type[Favorite]
_LIST_NAMES = {WatchlistItem: "watchlist", Favorite: "favorites"}


def list_items(db: Session, model: ListModel, user: User, paging: PageQuery) -> dict[str, Any]:
    query = (
        select(model)
        .where(model.user_id == user.id)
        .options(selectinload(model.title).selectinload(Title.genres))
        .order_by(model.added_at.desc(), model.title_id)
    )
    return paginate(db, query, paging)


def add_item(db: Session, model: ListModel, user: User, title_id: int) -> WatchlistItem | Favorite:
    if db.get(Title, title_id) is None:
        raise NotFoundError(f"Title {title_id} does not exist")
    item = model(user_id=user.id, title_id=title_id)
    db.add(item)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"This title is already in your {_LIST_NAMES[model]}") from exc
    db.refresh(item)
    return item


def remove_item(db: Session, model: ListModel, user: User, title_id: int) -> None:
    item = db.get(model, (user.id, title_id))
    if item is None:
        raise NotFoundError(f"This title is not in your {_LIST_NAMES[model]}")
    db.delete(item)
    db.commit()
