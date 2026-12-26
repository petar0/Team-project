from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.dependencies import DbSession, IdPath, require_admin
from app.schemas.common import Page, error_responses
from app.schemas.title import TitleDetail, TitleQuery, TitleSearchQuery, TitleSummary, TitleWrite
from app.services import titles

router = APIRouter(prefix="/titles", tags=["titles"], responses=error_responses())
admin_only = [Depends(require_admin)]


@router.get("", response_model=Page[TitleSummary], responses=error_responses(400))
def list_titles(filters: Annotated[TitleQuery, Query()], db: DbSession):
    """Browse the catalogue with filters, sorting and paging."""
    return titles.list_titles(db, filters)


# Must stay above /{title_id}, otherwise "search" would be read as an id.
@router.get("/search", response_model=Page[TitleSummary], responses=error_responses(400))
def search_titles(filters: Annotated[TitleSearchQuery, Query()], db: DbSession):
    """Find titles whose name or original name contains `q`."""
    return titles.search_titles(db, filters)


@router.get("/{title_id}", response_model=TitleDetail, responses=error_responses(404))
def get_title(title_id: IdPath, db: DbSession):
    return titles.get_title(db, title_id)


@router.post(
    "",
    response_model=TitleDetail,
    status_code=status.HTTP_201_CREATED,
    dependencies=admin_only,
    responses=error_responses(400, 401, 403, 409),
)
def create_title(data: TitleWrite, db: DbSession):
    """Administrator only."""
    return titles.create_title(db, data)


@router.put(
    "/{title_id}",
    response_model=TitleDetail,
    dependencies=admin_only,
    responses=error_responses(400, 401, 403, 404, 409),
)
def update_title(title_id: IdPath, data: TitleWrite, db: DbSession):
    """Administrator only. Replaces all fields; cast and crew come from the CSV import."""
    return titles.update_title(db, title_id, data)


@router.delete(
    "/{title_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=admin_only,
    responses=error_responses(401, 403, 404),
)
def delete_title(title_id: IdPath, db: DbSession):
    """Administrator only. Also removes its ratings and list entries."""
    titles.delete_title(db, title_id)
