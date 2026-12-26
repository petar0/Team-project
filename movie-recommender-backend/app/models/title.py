"""Catalogue tables: titles, genres, persons and the links between them."""

from enum import StrEnum

from sqlalchemy import CheckConstraint, Enum, Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class TitleType(StrEnum):
    MOVIE = "movie"
    SERIES = "series"


class PersonRole(StrEnum):
    ACTOR = "actor"
    DIRECTOR = "director"
    WRITER = "writer"


def _text_enum(enum_class: type[StrEnum], name: str) -> Enum:
    """Store the enum as text with a CHECK, which is easy to extend later."""
    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=20,
        values_callable=lambda members: [member.value for member in members],
    )


class Title(Base):
    __tablename__ = "titles"
    __table_args__ = (
        CheckConstraint("start_year BETWEEN 1870 AND 2100", name="start_year_range"),
        CheckConstraint("end_year >= start_year", name="end_after_start"),
        CheckConstraint("runtime_minutes > 0", name="runtime_positive"),
        CheckConstraint("external_rating BETWEEN 1 AND 10", name="external_rating_range"),
        CheckConstraint("external_votes >= 0", name="external_votes_positive"),
        # Trigram indexes make "contains" searches fast.
        Index(
            "ix_titles_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
        Index(
            "ix_titles_original_name_trgm",
            "original_name",
            postgresql_using="gin",
            postgresql_ops={"original_name": "gin_trgm_ops"},
        ),
        Index("ix_titles_title_type_start_year", "title_type", "start_year"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    imdb_id: Mapped[str] = mapped_column(String(15), unique=True)
    movielens_id: Mapped[int | None] = mapped_column(unique=True)
    tmdb_id: Mapped[int | None]
    title_type: Mapped[TitleType] = mapped_column(_text_enum(TitleType, "title_type"))
    name: Mapped[str] = mapped_column(String(500))
    original_name: Mapped[str | None] = mapped_column(String(500))
    start_year: Mapped[int | None] = mapped_column(index=True)
    end_year: Mapped[int | None]
    runtime_minutes: Mapped[int | None]
    overview: Mapped[str | None] = mapped_column(Text)
    poster_url: Mapped[str | None] = mapped_column(String(1000))

    # Rating data that comes from IMDb through the CSV files.
    external_rating: Mapped[float | None] = mapped_column(Float)
    external_votes: Mapped[int] = mapped_column(default=0, server_default="0")

    # Calculated by app/services/popularity.py from IMDb votes and our ratings.
    # Stored so that filtering and sorting can use an index.
    average_rating: Mapped[float | None] = mapped_column(Float, index=True)
    vote_count: Mapped[int] = mapped_column(default=0, server_default="0")
    popularity_score: Mapped[float] = mapped_column(
        Float, default=0, server_default="0", index=True
    )

    genres: Mapped[list["Genre"]] = relationship(secondary="title_genres", order_by="Genre.name")
    credits: Mapped[list["TitlePerson"]] = relationship(
        back_populates="title",
        order_by="TitlePerson.billing_order.nulls_last(), TitlePerson.person_id",
        passive_deletes=True,
        cascade="all, delete-orphan",
    )


class Genre(Base):
    __tablename__ = "genres"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)


class TitleGenre(Base):
    __tablename__ = "title_genres"

    title_id: Mapped[int] = mapped_column(
        ForeignKey("titles.id", ondelete="CASCADE"), primary_key=True
    )
    genre_id: Mapped[int] = mapped_column(
        ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class Person(Base):
    __tablename__ = "persons"

    id: Mapped[int] = mapped_column(primary_key=True)
    imdb_id: Mapped[str] = mapped_column(String(15), unique=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    birth_year: Mapped[int | None]


class TitlePerson(Base):
    __tablename__ = "title_persons"

    title_id: Mapped[int] = mapped_column(
        ForeignKey("titles.id", ondelete="CASCADE"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    # Part of the key because one person can both direct and act in a title.
    role: Mapped[PersonRole] = mapped_column(
        _text_enum(PersonRole, "person_role"), primary_key=True
    )
    character_name: Mapped[str | None] = mapped_column(String(500))
    billing_order: Mapped[int | None]

    title: Mapped[Title] = relationship(back_populates="credits")
    person: Mapped[Person] = relationship()
