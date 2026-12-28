"""Import the CSV files of Member 3. Safe to run again: rows are updated, not duplicated.

    python -m scripts.import_csv                    # folder from IMPORT_DIR
    python -m scripts.import_csv --dir data/real
    python -m scripts.import_csv --if-empty         # only when there are no titles yet
    python -m scripts.import_csv --dir data/real --replace-external-ratings
                                                    # also removes older MovieLens ratings

The whole import is one transaction. If any row is wrong, nothing is saved and
the file and line number are printed. The format is described in docs/csv_format.md.
"""

import argparse
import csv
import sys
from collections import Counter
from collections.abc import Iterable, Iterator
from itertools import batched
from pathlib import Path
from typing import Annotated, Any

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import Table, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import (
    ExternalRating,
    Genre,
    Person,
    PersonRole,
    Title,
    TitleGenre,
    TitlePerson,
)
from app.schemas.title import MAX_INT, PositiveInt, TitleFields
from app.services.popularity import refresh_popularity

BATCH_SIZE = 1000
MAX_ERRORS_SHOWN = 20

TitleId = Annotated[str, Field(pattern=r"^tt\d{7,10}$")]
PersonId = Annotated[str, Field(pattern=r"^nm\d{7,10}$")]


class ImportFailed(Exception):
    """The files contain a mistake. The message tells what to fix."""


class Row(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class TitleRow(TitleFields):
    genres: str = ""

    @property
    def genre_names(self) -> set[str]:
        return {name.strip() for name in self.genres.split("|") if name.strip()}


class PersonRow(Row):
    imdb_id: PersonId
    name: str = Field(min_length=1, max_length=200)
    birth_year: int | None = Field(default=None, ge=1, le=2100)


class TitlePersonRow(Row):
    title_imdb_id: TitleId
    person_imdb_id: PersonId
    role: PersonRole
    character_name: str | None = Field(default=None, max_length=500)
    billing_order: PositiveInt | None = None


class ExternalRatingRow(Row):
    source: str = Field(min_length=1, max_length=30)
    external_user_id: int = Field(ge=0, le=MAX_INT)
    title_imdb_id: TitleId
    score: int = Field(ge=1, le=10)
    rated_at: AwareDatetime | None = None


def read_rows[R: BaseModel](path: Path, model: type[R], key: tuple[str, ...]) -> list[R]:
    """Read and check a whole file, collecting all mistakes before failing."""
    rows: list[R] = []
    errors: list[str] = []
    seen: dict[tuple, int] = {}
    # utf-8-sig also accepts files saved by Excel.
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        header = set(reader.fieldnames or [])
        missing = [name for name in model.model_fields if name not in header]
        if missing:
            raise ImportFailed(f"{path.name}: missing columns: {', '.join(missing)}")
        for raw in reader:
            line = reader.line_num
            if None in raw or None in raw.values():
                errors.append(f"{path.name}, line {line}: wrong number of columns")
                continue
            try:
                # Empty cells use the default of the column.
                row = model.model_validate(
                    {name: raw[name] for name in model.model_fields if raw[name].strip()}
                )
            except ValidationError as exc:
                for error in exc.errors():
                    column = ".".join(map(str, error["loc"])) or "row"
                    errors.append(f"{path.name}, line {line}, {column}: {error['msg']}")
                continue
            identity = tuple(getattr(row, name) for name in key)
            if identity in seen:
                errors.append(f"{path.name}, line {line}: repeats line {seen[identity]}")
                continue
            seen[identity] = line
            rows.append(row)
    if errors:
        shown = "\n".join(errors[:MAX_ERRORS_SHOWN])
        hidden = len(errors) - MAX_ERRORS_SHOWN
        raise ImportFailed(shown + (f"\n... and {hidden} more" if hidden > 0 else ""))
    return rows


def upsert(
    db: Session,
    table: Table,
    rows: Iterable[dict[str, Any]],
    key: tuple[str, ...],
    keep_if_empty: tuple[str, ...] = (),
) -> None:
    """Insert rows; when the key already exists, update the other columns.

    Columns in keep_if_empty keep their stored value when the file has none.
    """
    for batch in batched(rows, BATCH_SIZE, strict=False):
        statement = insert(table).values(list(batch))
        new = statement.excluded
        changes = {
            name: func.coalesce(new[name], table.c[name]) if name in keep_if_empty else new[name]
            for name in batch[0]
            if name not in key
        }
        if changes:
            statement = statement.on_conflict_do_update(index_elements=key, set_=changes)
        else:
            statement = statement.on_conflict_do_nothing(index_elements=key)
        db.execute(statement)


def load_ids(db: Session, model: type[Title] | type[Person]) -> dict[str, int]:
    return {imdb_id: row_id for imdb_id, row_id in db.execute(select(model.imdb_id, model.id))}


def free_moved_movielens_ids(db: Session, rows: list[TitleRow]) -> None:
    """A MovieLens id is unique. If the file gives it to another title than before, the
    old title has to lose it first, otherwise the database refuses the import."""
    owner = {row.movielens_id: row.imdb_id for row in rows if row.movielens_id is not None}
    stored = db.execute(
        select(Title.imdb_id, Title.movielens_id).where(Title.movielens_id.is_not(None))
    )
    moved = [imdb_id for imdb_id, number in stored if owner.get(number, imdb_id) != imdb_id]
    for batch in batched(moved, BATCH_SIZE, strict=False):
        db.execute(update(Title).where(Title.imdb_id.in_(batch)).values(movielens_id=None))


def import_titles(db: Session, rows: list[TitleRow]) -> None:
    free_moved_movielens_ids(db, rows)
    upsert(
        db,
        Title.__table__,
        (row.model_dump(exclude={"genres"}) for row in rows),
        key=("imdb_id",),
        keep_if_empty=("overview", "poster_url", "movielens_id", "tmdb_id"),
    )
    names = {name for row in rows for name in row.genre_names}
    upsert(db, Genre.__table__, ({"name": name} for name in sorted(names)), key=("name",))

    genre_ids = {name: row_id for name, row_id in db.execute(select(Genre.name, Genre.id))}
    title_ids = load_ids(db, Title)
    # Replace the links, so a genre removed from the file also disappears here.
    for batch in batched(rows, BATCH_SIZE, strict=False):
        ids = [title_ids[row.imdb_id] for row in batch]
        db.execute(delete(TitleGenre).where(TitleGenre.title_id.in_(ids)))
    links = (
        {"title_id": title_ids[row.imdb_id], "genre_id": genre_ids[name]}
        for row in rows
        for name in row.genre_names
    )
    upsert(db, TitleGenre.__table__, links, key=("title_id", "genre_id"))


def import_title_persons(db: Session, rows: list[TitlePersonRow], skipped: Counter) -> None:
    title_ids, person_ids = load_ids(db, Title), load_ids(db, Person)
    links = []
    for row in rows:
        title_id = title_ids.get(row.title_imdb_id)
        person_id = person_ids.get(row.person_imdb_id)
        if title_id is None or person_id is None:
            skipped["title_persons.csv"] += 1
            continue
        values = row.model_dump(include={"role", "character_name", "billing_order"})
        links.append({"title_id": title_id, "person_id": person_id, **values})
    # Replace the cast of every title that is in the file.
    for batch in batched({link["title_id"] for link in links}, BATCH_SIZE, strict=False):
        db.execute(delete(TitlePerson).where(TitlePerson.title_id.in_(batch)))
    upsert(db, TitlePerson.__table__, links, key=("title_id", "person_id", "role"))


def import_external_ratings(
    db: Session, rows: list[ExternalRatingRow], skipped: Counter, replace: bool
) -> None:
    title_ids = load_ids(db, Title)
    if replace:
        # Only the sources in the file, for example "movielens". Ratings, lists and accounts
        # of our own users are in other tables and are never touched here.
        sources = {row.source for row in rows}
        db.execute(delete(ExternalRating).where(ExternalRating.source.in_(sources)))

    def known_rows() -> Iterator[dict[str, Any]]:
        for row in rows:
            title_id = title_ids.get(row.title_imdb_id)
            if title_id is None:
                skipped["external_ratings.csv"] += 1
            else:
                yield row.model_dump(exclude={"title_imdb_id"}) | {"title_id": title_id}

    key = ("source", "external_user_id", "title_id")
    upsert(db, ExternalRating.__table__, known_rows(), key=key)


def run_import(db: Session, folder: Path, replace_external_ratings: bool = False) -> Counter:
    """Import all files of a folder and return the number of skipped rows per file.

    With replace_external_ratings, older ratings of the same source disappear. This is
    how the random ratings of the sample make room for the real ones.
    """
    if not (folder / "titles.csv").is_file():
        raise ImportFailed(f"{folder / 'titles.csv'} does not exist")

    def read[R: BaseModel](name: str, model: type[R], key: tuple[str, ...]) -> list[R]:
        path = folder / name
        if not path.is_file():
            print(f"{name}: not in the folder, skipped")
            return []
        rows = read_rows(path, model, key)
        print(f"{name}: {len(rows)} rows")
        return rows

    titles = read("titles.csv", TitleRow, ("imdb_id",))
    persons = read("persons.csv", PersonRow, ("imdb_id",))
    credits = read("title_persons.csv", TitlePersonRow, ("title_imdb_id", "person_imdb_id", "role"))
    ratings = read(
        "external_ratings.csv",
        ExternalRatingRow,
        ("source", "external_user_id", "title_imdb_id"),
    )

    skipped: Counter = Counter()
    try:
        import_titles(db, titles)
        upsert(db, Person.__table__, (row.model_dump() for row in persons), key=("imdb_id",))
        import_title_persons(db, credits, skipped)
        import_external_ratings(db, ratings, skipped, replace_external_ratings)
        refresh_popularity(db)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ImportFailed(f"The database refused the data: {exc.orig}") from exc
    return skipped


def main() -> int:
    parser = argparse.ArgumentParser(description="Import titles, persons and ratings from CSV")
    parser.add_argument("--dir", type=Path, default=get_settings().import_dir)
    parser.add_argument("--if-empty", action="store_true", help="do nothing if titles exist")
    parser.add_argument(
        "--replace-external-ratings",
        action="store_true",
        help="remove older ratings of the same source, such as those of the sample",
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        if args.if_empty and db.scalar(select(Title.id).limit(1)) is not None:
            print("The database already has titles, import skipped")
            return 0
        try:
            skipped = run_import(db, args.dir, args.replace_external_ratings)
        except ImportFailed as exc:
            print(f"Import failed, nothing was saved.\n{exc}", file=sys.stderr)
            return 1
        for name, count in skipped.items():
            print(f"{name}: skipped {count} rows with an unknown title or person")
        for model in (Title, Person, Genre, TitleGenre, TitlePerson, ExternalRating):
            total = db.scalar(select(func.count()).select_from(model))
            print(f"  {model.__tablename__}: {total} rows in the database")
    return 0


if __name__ == "__main__":
    sys.exit(main())
