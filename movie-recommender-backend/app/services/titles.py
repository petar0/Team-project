from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.models import Genre, Title, TitlePerson
from app.schemas.title import SortBy, SortOrder, TitleQuery, TitleSearchQuery, TitleWrite
from app.services.genres import get_genres_by_id
from app.services.paging import paginate
from app.services.popularity import refresh_popularity

_SORT_COLUMNS = {
    SortBy.POPULARITY: Title.popularity_score,
    SortBy.RATING: Title.average_rating,
    SortBy.VOTES: Title.vote_count,
    SortBy.YEAR: Title.start_year,
    SortBy.NAME: func.lower(Title.name),
}


def has_any_genre(names: list[str]):
    """Condition: the title has at least one of these genres."""
    return Title.genres.any(func.lower(Genre.name).in_([name.strip().lower() for name in names]))


def _apply_filters(query: Select, filters: TitleQuery) -> Select:
    if filters.year_from and filters.year_to and filters.year_from > filters.year_to:
        raise BadRequestError("year_from cannot be later than year_to")
    if filters.min_rating and filters.max_rating and filters.min_rating > filters.max_rating:
        raise BadRequestError("min_rating cannot be higher than max_rating")

    if filters.title_type:
        query = query.where(Title.title_type == filters.title_type)
    if filters.genre:
        query = query.where(has_any_genre(filters.genre))
    if filters.year_from:
        query = query.where(Title.start_year >= filters.year_from)
    if filters.year_to:
        query = query.where(Title.start_year <= filters.year_to)
    if filters.min_rating:
        query = query.where(Title.average_rating >= filters.min_rating)
    if filters.max_rating:
        query = query.where(Title.average_rating <= filters.max_rating)
    return query


def _apply_sort(query: Select, filters: TitleQuery, default: Any = None) -> Select:
    if filters.sort_by is None and default is not None:
        column, order = default, SortOrder.DESC
    else:
        sort_by = filters.sort_by or SortBy.POPULARITY
        column = _SORT_COLUMNS[sort_by]
        order = SortOrder.ASC if sort_by == SortBy.NAME else SortOrder.DESC
    order = filters.order or order
    column = column.asc() if order == SortOrder.ASC else column.desc()
    # Several titles can have the same name or year, then the more popular one comes first.
    # The id makes the order stable, so no title repeats on two pages.
    return query.order_by(column.nulls_last(), Title.popularity_score.desc(), Title.id)


def list_titles(db: Session, filters: TitleQuery) -> dict[str, Any]:
    query = select(Title).options(selectinload(Title.genres))
    query = _apply_sort(_apply_filters(query, filters), filters)
    return paginate(db, query, filters)


def search_titles(db: Session, filters: TitleSearchQuery) -> dict[str, Any]:
    # autoescape treats % and _ as normal characters.
    matches = or_(
        Title.name.icontains(filters.q, autoescape=True),
        Title.original_name.icontains(filters.q, autoescape=True),
    )
    query = select(Title).options(selectinload(Title.genres)).where(matches)
    similarity = func.greatest(
        func.similarity(Title.name, filters.q),
        func.similarity(func.coalesce(Title.original_name, ""), filters.q),
    )
    query = _apply_sort(_apply_filters(query, filters), filters, default=similarity)
    return paginate(db, query, filters)


def get_title(db: Session, title_id: int) -> Title:
    title = db.scalar(
        select(Title)
        .where(Title.id == title_id)
        .options(
            selectinload(Title.genres),
            selectinload(Title.credits).joinedload(TitlePerson.person),
        )
    )
    if title is None:
        raise NotFoundError(f"Title {title_id} does not exist")
    return title


def _save(db: Session, title: Title, data: TitleWrite) -> Title:
    title.genres = get_genres_by_id(db, data.genre_ids)
    for field, value in data.model_dump(exclude={"genre_ids"}).items():
        setattr(title, field, value)
    db.add(title)
    try:
        refresh_popularity(db, _flushed_id(db, title))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Another title already has this imdb_id or movielens_id") from exc
    db.refresh(title)
    return title


def _flushed_id(db: Session, title: Title) -> int:
    db.flush()  # a new title gets its id here
    return title.id


def create_title(db: Session, data: TitleWrite) -> Title:
    return _save(db, Title(), data)


def update_title(db: Session, title_id: int, data: TitleWrite) -> Title:
    return _save(db, get_title(db, title_id), data)


def delete_title(db: Session, title_id: int) -> None:
    db.delete(get_title(db, title_id))
    db.commit()
