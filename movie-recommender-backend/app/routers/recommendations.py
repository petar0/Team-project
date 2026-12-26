from typing import Annotated

from fastapi import APIRouter, Query

from app.core.dependencies import CurrentUser, DbSession, IdPath, Limit
from app.models import TitleType
from app.schemas.common import error_responses
from app.schemas.recommendation import RecommendationList
from app.services import recommendations

router = APIRouter(prefix="/recommendations", tags=["recommendations"], responses=error_responses())


@router.get("", response_model=RecommendationList, responses=error_responses(401))
def for_me(user: CurrentUser, db: DbSession, limit: Limit = 10):
    """Personal recommendations, without titles you rated or marked as favourite."""
    return {"items": recommendations.recommend_for_user(db, user, limit)}


@router.get("/popular", response_model=RecommendationList)
def popular(
    db: DbSession,
    limit: Limit = 10,
    title_type: TitleType | None = None,
    genre: Annotated[list[str] | None, Query(max_length=20)] = None,
):
    """Highest weighted rating, which combines the average and the number of votes."""
    return {"items": recommendations.popular(db, limit, title_type, genre or ())}


@router.get(
    "/similar/{title_id}", response_model=RecommendationList, responses=error_responses(404)
)
def similar(title_id: IdPath, db: DbSession, limit: Limit = 10):
    return {"items": recommendations.similar_titles(db, title_id, limit)}
