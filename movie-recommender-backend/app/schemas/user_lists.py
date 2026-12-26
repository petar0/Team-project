"""Ratings, watchlist and favourites."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel
from app.schemas.title import PositiveInt, TitleSummary


class RatingUpdate(BaseModel):
    score: int = Field(ge=1, le=10, strict=True, description="Whole number from 1 to 10")


class RatingCreate(RatingUpdate):
    title_id: PositiveInt


class RatingOut(ORMModel):
    score: int
    created_at: datetime
    updated_at: datetime
    title: TitleSummary


class ListItemCreate(BaseModel):
    title_id: PositiveInt


class ListItemOut(ORMModel):
    added_at: datetime
    title: TitleSummary
