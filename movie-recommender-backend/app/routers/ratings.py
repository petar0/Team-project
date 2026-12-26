from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.dependencies import CurrentUser, DbSession, IdPath
from app.schemas.common import Page, PageQuery, error_responses
from app.schemas.user_lists import RatingCreate, RatingOut, RatingUpdate
from app.services import ratings

router = APIRouter(prefix="/ratings", tags=["ratings"], responses=error_responses(401))


@router.get("", response_model=Page[RatingOut])
def list_ratings(paging: Annotated[PageQuery, Query()], user: CurrentUser, db: DbSession):
    """Your own ratings, newest first."""
    return ratings.list_ratings(db, user, paging)


@router.post(
    "",
    response_model=RatingOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(404, 409),
)
def create_rating(data: RatingCreate, user: CurrentUser, db: DbSession):
    return ratings.create_rating(db, user, data)


@router.get("/{title_id}", response_model=RatingOut, responses=error_responses(404))
def get_rating(title_id: IdPath, user: CurrentUser, db: DbSession):
    return ratings.get_rating(db, user, title_id)


@router.put("/{title_id}", response_model=RatingOut, responses=error_responses(404))
def update_rating(title_id: IdPath, data: RatingUpdate, user: CurrentUser, db: DbSession):
    return ratings.update_rating(db, user, title_id, data.score)


@router.delete(
    "/{title_id}", status_code=status.HTTP_204_NO_CONTENT, responses=error_responses(404)
)
def delete_rating(title_id: IdPath, user: CurrentUser, db: DbSession):
    ratings.delete_rating(db, user, title_id)
