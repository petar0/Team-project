from pydantic import BaseModel, Field

from app.schemas.title import Rounded, TitleSummary


class RecommendationOut(BaseModel):
    title: TitleSummary
    score: Rounded = Field(description="Comparable only between items of the same algorithm")
    reason: str
    algorithm: str


class RecommendationList(BaseModel):
    items: list[RecommendationOut]
