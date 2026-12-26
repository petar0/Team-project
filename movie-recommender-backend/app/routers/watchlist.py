from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.dependencies import CurrentUser, DbSession, IdPath
from app.models import WatchlistItem
from app.schemas.common import Page, PageQuery, error_responses
from app.schemas.user_lists import ListItemCreate, ListItemOut
from app.services import user_lists

router = APIRouter(prefix="/watchlist", tags=["watchlist"], responses=error_responses(401))


@router.get("", response_model=Page[ListItemOut])
def list_watchlist(paging: Annotated[PageQuery, Query()], user: CurrentUser, db: DbSession):
    """Your own watchlist, newest first."""
    return user_lists.list_items(db, WatchlistItem, user, paging)


@router.post(
    "",
    response_model=ListItemOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(404, 409),
)
def add_to_watchlist(data: ListItemCreate, user: CurrentUser, db: DbSession):
    return user_lists.add_item(db, WatchlistItem, user, data.title_id)


@router.delete(
    "/{title_id}", status_code=status.HTTP_204_NO_CONTENT, responses=error_responses(404)
)
def remove_from_watchlist(title_id: IdPath, user: CurrentUser, db: DbSession):
    user_lists.remove_item(db, WatchlistItem, user, title_id)
