from enum import StrEnum
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.models import PersonRole, TitleType
from app.schemas.common import ORMModel, PageQuery

MAX_INT = 2_147_483_647
Year = Annotated[int, Field(ge=1870, le=2100)]
Score = Annotated[float, Field(ge=1, le=10)]
Rounded = Annotated[float, AfterValidator(lambda value: round(value, 2))]  # for display
PositiveInt = Annotated[int, Field(ge=1, le=MAX_INT)]


class SortBy(StrEnum):
    POPULARITY = "popularity"
    RATING = "rating"
    VOTES = "votes"
    YEAR = "year"
    NAME = "name"


class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"


class TitleQuery(PageQuery):
    title_type: TitleType | None = None
    genre: list[str] = Field(default=[], max_length=20, description="Matches any listed genre")
    year_from: int | None = Field(default=None, ge=1870, le=2100)
    year_to: int | None = Field(default=None, ge=1870, le=2100)
    min_rating: float | None = Field(default=None, ge=1, le=10)
    max_rating: float | None = Field(default=None, ge=1, le=10)
    sort_by: SortBy | None = Field(
        default=None, description="Default: popularity, or best name match when searching"
    )
    order: SortOrder | None = Field(
        default=None, description="Default: asc for name, desc for everything else"
    )


class TitleSearchQuery(TitleQuery):
    model_config = ConfigDict(str_strip_whitespace=True)

    q: str = Field(min_length=1, max_length=200, description="Part of the title name")


class GenreOut(ORMModel):
    id: int
    name: str


class TitleSummary(ORMModel):
    id: int
    imdb_id: str
    title_type: TitleType
    name: str
    start_year: int | None
    end_year: int | None
    runtime_minutes: int | None
    poster_url: str | None
    average_rating: Rounded | None
    vote_count: int
    popularity_score: Rounded
    genres: list[GenreOut]


class PersonOut(ORMModel):
    id: int
    name: str
    birth_year: int | None


class CreditOut(ORMModel):
    person: PersonOut
    role: PersonRole
    character_name: str | None
    billing_order: int | None


class TitleDetail(TitleSummary):
    original_name: str | None
    overview: str | None
    external_rating: float | None
    external_votes: int
    movielens_id: int | None
    tmdb_id: int | None
    credits: list[CreditOut]


class TitleFields(BaseModel):
    """Rules for title data, shared by the API and the CSV import."""

    model_config = ConfigDict(str_strip_whitespace=True)

    imdb_id: str = Field(pattern=r"^tt\d{7,10}$")
    title_type: TitleType
    name: str = Field(min_length=1, max_length=500)
    original_name: str | None = Field(default=None, max_length=500)
    start_year: Year | None = None
    end_year: Year | None = None
    runtime_minutes: PositiveInt | None = None
    external_rating: Score | None = None
    external_votes: int = Field(default=0, ge=0, le=MAX_INT)
    movielens_id: PositiveInt | None = None
    tmdb_id: PositiveInt | None = None
    overview: str | None = Field(default=None, max_length=5000)
    poster_url: str | None = Field(default=None, max_length=1000, pattern=r"^https?://")

    @model_validator(mode="after")
    def check_years(self) -> Self:
        if self.end_year is not None:
            if self.start_year is None or self.end_year < self.start_year:
                raise ValueError("end_year needs a start_year that is not later than it")
        return self


class TitleWrite(TitleFields):
    genre_ids: list[int] = Field(default=[], max_length=50)
