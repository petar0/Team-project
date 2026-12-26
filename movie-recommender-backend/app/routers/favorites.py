from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.dependencies import CurrentUser, DbSession, IdPath
from app.models import Favorite
from app.schemas.common import Page, PageQuery, error_responses
from app.schemas.user_lists import ListItemCreate, ListItemOut
from app.services import user_lists

router = APIRouter(prefix="/favorites", tags=["favorites"], responses=error_responses(401))


@router.get("", response_model=Page[ListItemOut])
def list_favorites(paging: Annotated[PageQuery, Query()], user: CurrentUser, db: DbSession):
    """Your own favorites, newest first."""
    return user_lists.list_items(db, Favorite, user, paging)


@router.post(
    "",
    response_model=ListItemOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(404, 409),
)
def add_to_favorites(data: ListItemCreate, user: CurrentUser, db: DbSession):
    return user_lists.add_item(db, Favorite, user, data.title_id)


@router.delete(
    "/{title_id}", status_code=status.HTTP_204_NO_CONTENT, responses=error_responses(404)
)
def remove_from_favorites(title_id: IdPath, user: CurrentUser, db: DbSession):
    user_lists.remove_item(db, Favorite, user, title_id)
