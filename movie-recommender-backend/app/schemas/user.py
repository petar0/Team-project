from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr, Field

from app.schemas.common import ORMModel
from app.schemas.title import GenreOut

Email = Annotated[EmailStr, AfterValidator(str.lower)]
Username = Annotated[str, Field(min_length=3, max_length=50, pattern=r"^[\w.-]+$")]


class ProfileUpdate(BaseModel):
    email: Email
    username: Username


class UserCreate(ProfileUpdate):
    password: str = Field(min_length=8, max_length=128)


class UserOut(ORMModel):
    id: int
    email: str
    username: str
    is_admin: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class PreferencesUpdate(BaseModel):
    genre_ids: list[int] = Field(max_length=50, description="Replaces the previous list")


class PreferencesOut(BaseModel):
    genres: list[GenreOut]
