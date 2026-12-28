"""The catalogue as one table, for algorithms that compare the titles themselves.

Example:
    with SessionLocal() as db:
        catalogue = load_catalogue(db)
"""

import pandas as pd
from sqlalchemy import Text, cast, func, select
from sqlalchemy.orm import Session

from app.models import Genre, Person, PersonRole, Title, TitleGenre, TitlePerson

_ROLE_COLUMNS = {
    PersonRole.DIRECTOR: "directors",
    PersonRole.WRITER: "writers",
    PersonRole.ACTOR: "actors",
}
_LIST_COLUMNS = ["genres", *_ROLE_COLUMNS.values()]


def load_catalogue(db: Session) -> pd.DataFrame:
    """One row for each title, the most popular first, in the order of /recommendations/popular.

    Columns: imdb_id, title_type, name, overview, start_year, vote_count and the
    lists genres, directors, writers and actors. A title without genres or people
    has empty lists.

    People are written as "nm0634240 Christopher Nolan". The id keeps two people
    with the same name apart, and the name can be shown to the user.
    """
    titles = pd.DataFrame(
        db.execute(
            select(
                Title.id,
                Title.imdb_id,
                Title.title_type,
                Title.name,
                Title.overview,
                Title.start_year,
                Title.vote_count,
            ).order_by(Title.popularity_score.desc(), Title.id)
        ).all(),
        columns=["id", "imdb_id", "title_type", "name", "overview", "start_year", "vote_count"],
    )

    genres = db.execute(
        select(TitleGenre.title_id, Genre.name)
        .join(Genre, Genre.id == TitleGenre.genre_id)
        .order_by(Genre.name)
    )
    links = [(title_id, "genres", name) for title_id, name in genres]

    # Every person is loaded once, because a big catalogue mentions the same ones often.
    people = {
        person_id: f"{imdb_id} {name}"
        for person_id, imdb_id, name in db.execute(select(Person.id, Person.imdb_id, Person.name))
    }
    credits = db.execute(
        select(TitlePerson.title_id, TitlePerson.role, TitlePerson.person_id).order_by(
            TitlePerson.billing_order.nulls_last(), TitlePerson.person_id
        )
    )
    links += [
        (title_id, _ROLE_COLUMNS[role], people[person_id]) for title_id, role, person_id in credits
    ]

    lists: dict[str, dict[int, list[str]]] = {column: {} for column in _LIST_COLUMNS}
    for title_id, column, value in links:
        lists[column].setdefault(title_id, []).append(value)
    for column, values in lists.items():
        titles[column] = [values.get(title_id, []) for title_id in titles["id"]]
    return titles.drop(columns="id")


def catalogue_version(db: Session) -> tuple:
    """A fingerprint of the metadata. It changes when, and only when, load_catalogue()
    returns other metadata, no matter if the API or an import changed the database.

    Votes and popularity are left out on purpose: they change with every rating.
    PostgreSQL calculates it, about 0.3 seconds for 50,000 titles.
    """
    sources = [
        (Title.id, Title.imdb_id, Title.title_type, Title.name, Title.overview, Title.start_year),
        (Genre.id, Genre.name),
        (TitleGenre.title_id, TitleGenre.genre_id),
        (Person.id, Person.imdb_id, Person.name),
        (
            TitlePerson.title_id,
            TitlePerson.person_id,
            TitlePerson.role,
            TitlePerson.billing_order,
        ),
    ]
    version: list = []
    for columns in sources:
        # A row is hashed as text, for example (5,tt0133093,movie,...). The order of the
        # rows does not matter in a sum.
        row_hash = func.hashtextextended(cast(func.row(*columns), Text), 0)
        version += db.execute(select(func.count(), func.sum(row_hash))).one()
    return tuple(version)
