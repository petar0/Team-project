from fastapi import APIRouter

from app.core.dependencies import DbSession
from app.schemas.title import GenreOut
from app.services import genres

router = APIRouter(prefix="/genres", tags=["titles"])


@router.get("", response_model=list[GenreOut])
def list_genres(db: DbSession):
    return genres.list_genres(db)
