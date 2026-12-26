"""Shapes shared by several endpoints."""

from pydantic import BaseModel, ConfigDict, Field


class PageQuery(BaseModel):
    page: int = Field(default=1, ge=1, le=100_000)
    page_size: int = Field(default=20, ge=1, le=100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


class ORMModel(BaseModel):
    """Response model that can be filled directly from a database object."""

    model_config = ConfigDict(from_attributes=True)


class ErrorResponse(BaseModel):
    detail: str


class FieldError(BaseModel):
    field: str
    message: str


class ValidationErrorResponse(ErrorResponse):
    errors: list[FieldError]


class HealthResponse(BaseModel):
    status: str
    database: str
    recommender: str


def error_responses(*codes: int) -> dict[int | str, dict]:
    """Describe the possible errors of an endpoint in Swagger."""
    models: dict[int | str, dict] = {code: {"model": ErrorResponse} for code in codes}
    models[422] = {"model": ValidationErrorResponse}
    return models
