import shutil
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.models import Base, ExternalRating, Title, User
from scripts.import_csv import ImportFailed, run_import

SAMPLE = Path("data/sample")


def table_sizes(db) -> dict[str, int]:
    return {
        table.name: db.scalar(select(func.count()).select_from(table))
        for table in Base.metadata.sorted_tables
    }


@pytest.fixture
def folder(tmp_path) -> Path:
    for file in SAMPLE.glob("*.csv"):
        shutil.copy(file, tmp_path)
    return tmp_path


def edit(folder: Path, name: str, old: str, new: str) -> None:
    path = folder / name
    content = path.read_text(encoding="utf-8")
    assert old in content
    path.write_text(content.replace(old, new, 1), encoding="utf-8")


def test_second_import_adds_nothing(db):
    run_import(db, SAMPLE)
    first = table_sizes(db)
    assert first["titles"] == 30 and first["external_ratings"] == 135
    run_import(db, SAMPLE)
    assert table_sizes(db) == first


def test_second_import_updates_changed_rows(db, folder):
    run_import(db, folder)
    edit(folder, "titles.csv", "The Matrix,The Matrix,1999", "Matrix,The Matrix,1999.0")
    edit(folder, "titles.csv", "136,Action|Sci-Fi", "136,Action")
    run_import(db, folder)
    db.expire_all()
    title = db.scalar(select(Title).where(Title.imdb_id == "tt0133093"))
    assert (title.name, title.start_year) == ("Matrix", 1999)
    assert [genre.name for genre in title.genres] == ["Action"]


def test_movielens_people_do_not_become_users(db):
    run_import(db, SAMPLE)
    assert db.scalar(select(func.count()).select_from(ExternalRating)) > 0
    assert db.scalar(select(func.count()).select_from(User)) == 0


@pytest.mark.parametrize(
    ("file", "old", "new", "message"),
    [
        ("titles.csv", "tt0068646,movie", "tt0068646,film", "line 3, title_type"),
        ("titles.csv", "tt0068646", "tt0111161", "line 3: repeats line 2"),
        ("titles.csv", "start_year", "year", "missing columns: start_year"),
        ("persons.csv", ",1937", "", "line 2: wrong number of columns"),
        ("external_ratings.csv", "movielens,1,", "movielens,x,", "line 2, external_user_id"),
    ],
)
def test_mistake_is_reported_and_nothing_is_saved(db, folder, file, old, new, message):
    edit(folder, file, old, new)
    with pytest.raises(ImportFailed, match=message):
        run_import(db, folder)
    assert table_sizes(db)["titles"] == 0


def test_rows_with_unknown_title_are_skipped(db, folder):
    with (folder / "external_ratings.csv").open("a", encoding="utf-8") as file:
        file.write("movielens,1,tt9999999,8,\n")
    assert run_import(db, folder) == {"external_ratings.csv": 1}
