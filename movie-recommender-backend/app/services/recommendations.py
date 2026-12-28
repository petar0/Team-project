"""Combines the pluggable algorithm with the built-in popularity fallback."""

import logging
import math
from collections.abc import Callable, Collection

from sqlalchemy import Float, cast, func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Favorite, Rating, Title, TitleGenre, TitleType, User
from app.recommenders.base import Recommendation, Recommender, UserProfile
from app.recommenders.registry import get_recommender
from app.schemas.recommendation import RecommendationOut
from app.schemas.title import TitleSummary
from app.services.titles import get_title, has_any_genre

logger = logging.getLogger(__name__)


def _item(title: Title, score: float, reason: str, algorithm: str) -> RecommendationOut:
    return RecommendationOut(
        title=TitleSummary.model_validate(title), score=score, reason=reason, algorithm=algorithm
    )


def popular(
    db: Session,
    limit: int,
    title_type: TitleType | None = None,
    genres: Collection[str] = (),
    exclude: Collection[int] = (),
) -> list[RecommendationOut]:
    """Titles with the highest popularity score that have at least one vote."""
    query = select(Title).options(selectinload(Title.genres)).where(Title.vote_count > 0)
    if title_type:
        query = query.where(Title.title_type == title_type)
    if genres:
        query = query.where(has_any_genre(list(genres)))
    if exclude:
        query = query.where(Title.id.not_in(exclude))
    titles = db.scalars(query.order_by(Title.popularity_score.desc(), Title.id).limit(limit))

    wanted = {name.strip().lower() for name in genres}
    items = []
    for title in titles:
        matching = [genre.name for genre in title.genres if genre.name.lower() in wanted]
        reason = f"Popular in {', '.join(matching)}" if matching else "Popular with everyone"
        items.append(_item(title, title.popularity_score, reason, "popularity"))
    return items


def _run_algorithm(
    db: Session,
    call: Callable[[Recommender], list[Recommendation]],
    limit: int,
    exclude: Collection[int],
) -> list[RecommendationOut]:
    """Ask the configured algorithm and keep only results we can show.

    Any failure is logged and gives an empty list, so the user still gets
    popular titles instead of an error.
    """
    recommender = get_recommender()
    if recommender is None:
        return []
    try:
        # float() also accepts numpy numbers; NaN cannot be sent as JSON.
        results = {
            result.imdb_id: (float(result.score), str(result.reason))
            for result in reversed(call(recommender))
            if math.isfinite(result.score)
        }
    except Exception:
        logger.exception("The recommendation algorithm failed, using popular titles")
        return []

    titles = db.scalars(
        select(Title)
        .options(selectinload(Title.genres))
        .where(Title.imdb_id.in_(results), Title.id.not_in(exclude))
    )
    found = {title.imdb_id: title for title in titles}
    name = type(recommender).__name__
    # Sort by the exact score: the one in the answer is rounded, so close results would
    # be shuffled. Equal scores keep the order of the algorithm (results is reversed).
    ranked = sorted(reversed(results.items()), key=lambda item: item[1][0], reverse=True)
    return [
        _item(found[imdb_id], score, reason, name)
        for imdb_id, (score, reason) in ranked
        if imdb_id in found
    ][:limit]


def recommend_for_user(db: Session, user: User, limit: int) -> list[RecommendationOut]:
    rated = db.execute(
        select(Title.id, Title.imdb_id, Rating.score)
        .join(Rating, Rating.title_id == Title.id)
        .where(Rating.user_id == user.id)
    ).all()
    favorites = db.execute(
        select(Title.id, Title.imdb_id)
        .join(Favorite, Favorite.title_id == Title.id)
        .where(Favorite.user_id == user.id)
    ).all()
    genres = {genre.name for genre in user.preferred_genres}
    profile = UserProfile(
        user_id=user.id,
        ratings={row.imdb_id: row.score for row in rated},
        favorites=frozenset(row.imdb_id for row in favorites),
        preferred_genres=frozenset(genres),
    )
    # The user already knows these titles.
    seen = {row.id for row in rated} | {row.id for row in favorites}

    # Ask for extra results, because the ones already seen are removed.
    items = _run_algorithm(
        db, lambda algorithm: algorithm.recommend_for_user(profile, limit + len(seen)), limit, seen
    )
    if genres:
        items += _more_popular(db, items, limit, seen, genres=genres)
    items += _more_popular(db, items, limit, seen)
    return items


def _more_popular(
    db: Session,
    items: list[RecommendationOut],
    limit: int,
    seen: set[int],
    genres: Collection[str] = (),
    title_type: TitleType | None = None,
) -> list[RecommendationOut]:
    """Popular titles for the places that are still free."""
    free = limit - len(items)
    if free <= 0:
        return []
    exclude = seen | {item.title.id for item in items}
    return popular(db, free, title_type=title_type, genres=genres, exclude=exclude)


def similar_titles(db: Session, title_id: int, limit: int) -> list[RecommendationOut]:
    title = get_title(db, title_id)
    items = _run_algorithm(
        db, lambda algorithm: algorithm.similar_titles(title.imdb_id, limit), limit, {title.id}
    )
    return items or _similar_by_genre(db, title, limit)


def _similar_by_genre(db: Session, title: Title, limit: int) -> list[RecommendationOut]:
    """Share of common genres (Jaccard index), then popularity."""
    genre_ids = [genre.id for genre in title.genres]
    if not genre_ids:
        return popular(db, limit, title_type=title.title_type, exclude={title.id})

    shared = func.count().filter(TitleGenre.genre_id.in_(genre_ids))
    similarity = cast(shared, Float) / (len(genre_ids) + func.count() - shared)
    ranked = (
        select(TitleGenre.title_id, similarity.label("similarity"))
        .where(TitleGenre.title_id != title.id)
        .group_by(TitleGenre.title_id)
        .having(shared > 0)
        .subquery()
    )
    rows = db.execute(
        select(Title, ranked.c.similarity)
        .join(ranked, ranked.c.title_id == Title.id)
        .options(selectinload(Title.genres))
        .order_by(ranked.c.similarity.desc(), Title.popularity_score.desc(), Title.id)
        .limit(limit)
    )
    own = {genre.name for genre in title.genres}
    items = []
    for other, score in rows:
        common = ", ".join(genre.name for genre in other.genres if genre.name in own)
        items.append(_item(other, score, f"Shares genres: {common}", "genre_similarity"))
    return items
