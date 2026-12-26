"""All SQLAlchemy models. Importing this package registers every table."""

from app.models.base import Base
from app.models.external_rating import ExternalRating
from app.models.title import (
    Genre,
    Person,
    PersonRole,
    Title,
    TitleGenre,
    TitlePerson,
    TitleType,
)
from app.models.user import Favorite, Rating, User, UserPreference, WatchlistItem

__all__ = [
    "Base",
    "ExternalRating",
    "Favorite",
    "Genre",
    "Person",
    "PersonRole",
    "Rating",
    "Title",
    "TitleGenre",
    "TitlePerson",
    "TitleType",
    "User",
    "UserPreference",
    "WatchlistItem",
]
