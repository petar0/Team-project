"""The pipeline from the original files to the database, with small invented files."""

import json
import shutil
import sys
from contextlib import nullcontext
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import func, select

from app.models import (
    ExternalRating,
    Favorite,
    Rating,
    Title,
    TitlePerson,
    User,
    WatchlistItem,
)
from app.recommenders.base import UserProfile
from app.recommenders.catalogue import load_catalogue
from app.recommenders.content_based import ContentModel
from app.recommenders.evaluation import load_interactions
from scripts import prepare_dataset, report_dataset
from scripts.dataset import imdb, sources
from scripts.dataset.build import build
from scripts.dataset.movielens import to_imdb_id
from scripts.dataset.sources import DatasetError, Source, fetch
from scripts.import_csv import run_import
from tests.dataset_files import write_gz, write_movielens, write_raw_files

SAMPLE = Path("data/sample")


@pytest.fixture
def raw(tmp_path) -> Path:
    write_raw_files(tmp_path / "raw")
    return tmp_path / "raw"


@pytest.fixture
def result(raw, tmp_path) -> Path:
    build(raw, tmp_path / "real")
    return tmp_path / "real"


def read(folder: Path, name: str, key: str) -> pd.DataFrame:
    # Everything as text and without guessing, because a person can be called "Null".
    table = pd.read_csv(folder / f"{name}.csv", dtype=str, keep_default_na=False)
    return table.set_index(key, drop=False)


# --- Ids


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0114709", "tt0114709"),
        ("114709", "tt0114709"),
        ("114709.0", "tt0114709"),
        ("tt0114709", "tt0114709"),
        ("12345678", "tt12345678"),
        (" 42 ", "tt0000042"),
        ("", None),
        ("0", None),
        ("abc", None),
        (None, None),
        (float("nan"), None),
    ],
)
def test_imdb_ids_from_movielens(value, expected):
    assert to_imdb_id(value) == expected


# --- Cleaning and merging


def test_titles_are_chosen_and_cleaned(result):
    titles = read(result, "titles", "imdb_id")
    # MovieLens movies stay even when nobody knows them. IMDb-only titles need votes,
    # genres and a year, and are neither games, episodes nor for adults.
    assert set(titles.index) == {
        *("tt0000101", "tt0000102", "tt0000103", "tt0000105", "tt0000106"),
        *("tt0000201", "tt12345678"),
    }
    amelie = titles.loc["tt0000101"]
    assert (amelie["name"], amelie["genres"]) == ("Amélie", "Comedy|Romance")
    assert (amelie["movielens_id"], amelie["tmdb_id"]) == ("1", "194")
    assert (amelie["external_rating"], amelie["external_votes"]) == ("8.3", "800000")
    # Text that pandas likes to turn into a missing value
    assert titles.loc["tt0000102", "original_name"] == "None"


def test_unknown_and_impossible_values_become_empty(result):
    titles = read(result, "titles", "imdb_id")
    assert not (titles == "\\N").any().any()
    series = titles.loc["tt12345678"]
    assert series["title_type"] == "series"
    assert series["end_year"] == ""  # it was before the start
    assert series["runtime_minutes"] == ""  # it was 99,999 minutes
    # Descriptions and pictures are not in the datasets, and we do not invent them.
    assert set(titles["overview"]) == set(titles["poster_url"]) == {""}


def test_genres_come_from_movielens_only_when_imdb_has_none(result):
    titles = read(result, "titles", "imdb_id")
    # "Children|IMAX": one name is translated, the other one is not a genre.
    assert titles.loc["tt0000103", "genres"] == "Family"


def test_every_excluded_movie_has_a_reason(result):
    excluded = read(result, "excluded_movielens", "movielens_id")
    assert excluded["reason"].to_dict() == {
        "4": "IMDb type videoGame is not a film or series",
        "6": "links.csv has no IMDb id",
        "7": "IMDb does not have this id any more",
        "8": "entered twice",
        "9": "links.csv has no IMDb id",
    }
    movielens = json.loads((result / "summary.json").read_text(encoding="utf-8"))["movielens"]
    # Movie 8 was merged with movie 1, so it is matched and not lost.
    assert (movielens["matched_movies"], movielens["movies"]) == (6, 10)


def test_ratings_are_doubled_merged_and_unique(result):
    ratings = read(result, "external_ratings", "external_user_id")
    rows = list(ratings[["external_user_id", "title_imdb_id", "score"]].itertuples(index=False))
    assert [tuple(row) for row in rows] == [
        ("1", "tt0000102", "1"),  # half a star
        ("1", "tt0000101", "10"),  # rated as movie 1 and 8, the newer opinion counts
        ("2", "tt0000101", "9"),
        ("2", "tt0000103", "6"),
        ("3", "tt0000105", "9"),  # 9 stars and 3.3 stars do not exist and are left out
    ]
    assert ratings.iloc[0]["rated_at"] == "2001-09-09T01:48:20Z"


def test_credits(result):
    credits = read(result, "title_persons", "title_imdb_id")
    amelie = credits.loc["tt0000101"].sort_values(["role", "billing_order"])
    people = list(amelie[["role", "person_imdb_id", "character_name"]].itertuples(index=False))
    assert [tuple(row) for row in people] == [
        ("actor", "nm0000011", "Amélie / Narrator / Again"),  # two lines in the file
        ("actor", "nm0000012", "Nino"),
        ("director", "nm0000001", ""),
        ("writer", "nm0000001", ""),
        ("writer", "nm0000002", ""),
    ]
    cast = credits.loc["tt12345678"]
    assert (cast["role"] == "actor").sum() == 10
    # Every credit points to a title and a person of the other files.
    assert set(credits.index) <= set(read(result, "titles", "imdb_id").index)
    assert set(credits["person_imdb_id"]) == set(read(result, "persons", "imdb_id").index)


def test_same_input_gives_the_same_files(raw, result, tmp_path):
    build(raw, tmp_path / "again")
    assert not list(result.glob("*.part"))
    for path in result.iterdir():
        assert path.read_bytes() == (tmp_path / "again" / path.name).read_bytes(), path.name


def test_limits_can_be_changed(raw, tmp_path):
    build(raw, tmp_path / "strict", min_movie_votes=40_000, min_series_votes=40_000)
    titles = read(tmp_path / "strict", "titles", "imdb_id")
    assert set(titles.index) == {f"tt000010{number}" for number in (1, 2, 3, 5, 6)}


# --- Wrong files


def test_damaged_imdb_file(raw, tmp_path):
    path = raw / "title.crew.tsv.gz"
    path.write_bytes(path.read_bytes()[:-20])
    with pytest.raises(DatasetError, match="title.crew.tsv.gz is incomplete"):
        build(raw, tmp_path / "real")
    assert not list((tmp_path / "real").glob("*.csv"))


def test_empty_files(raw, tmp_path):
    write_gz(raw / "title.basics.tsv.gz", "tconst", [])
    with pytest.raises(DatasetError, match="has no column"):
        build(raw, tmp_path / "real")
    header = "tconst titleType primaryTitle originalTitle isAdult startYear endYear"
    write_gz(raw / "title.basics.tsv.gz", f"{header} runtimeMinutes genres", [])
    with pytest.raises(DatasetError, match="No title is left"):
        build(raw, tmp_path / "real")


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"links": "movieId,imdbId\n1,0000101\n"}, "has no column tmdbId|unexpected values"),
        ({"ratings": "userId,movieId,rating,timestamp\n1,1,good,5\n"}, "unexpected values"),
    ],
)
def test_wrong_movielens_file(raw, tmp_path, changes, message):
    write_movielens(raw, **changes)
    with pytest.raises(DatasetError, match=message):
        build(raw, tmp_path / "real")


def test_missing_file_is_explained(raw, tmp_path, monkeypatch, capsys):
    (raw / "name.basics.tsv.gz").unlink()
    arguments = ["prepare_dataset", "build", "--raw", str(raw), "--output", str(tmp_path / "real")]
    monkeypatch.setattr(sys, "argv", arguments)
    assert prepare_dataset.main() == 1
    assert "download the files first" in capsys.readouterr().err


def test_broken_lines_are_left_out(tmp_path):
    path = tmp_path / "file.tsv.gz"
    write_gz(path, "tconst name", [("tt1", "ok"), ("tt2", "a", "b"), ("tt3", ""), ("tt4", "\\N")])
    table = imdb.read_rows(path, ["tconst", "name"], keep={"tt1", "tt2", "tt3", "tt4"})
    assert table.values.tolist() == [["tt1", "ok"], ["tt3", ""], ["tt4", None]]
    assert table.attrs["broken_lines"] == 1


# --- Downloads. The addresses are files of this computer, no test needs the internet.


@pytest.fixture
def source(raw) -> Source:
    return Source("title.crew.tsv.gz", (raw / "title.crew.tsv.gz").as_uri(), ("tconst",))


def test_download_once_and_remember_the_origin(source, tmp_path, monkeypatch):
    folder = tmp_path / "new"
    manifest = fetch(folder, [source])
    entry = manifest["title.crew.tsv.gz"]
    assert entry["url"] == source.url
    assert entry["bytes"] == (folder / source.file).stat().st_size
    assert len(entry["sha256"]) == 64
    assert not list(folder.glob("*.part"))

    def forbidden(*_):
        raise AssertionError("downloaded again")

    monkeypatch.setattr(sources, "_download", forbidden)
    assert fetch(folder, [source]) == manifest


def test_file_from_a_browser_is_checked_and_used(source, raw, tmp_path, monkeypatch):
    folder = tmp_path / "new"
    folder.mkdir()
    shutil.copy(raw / source.file, folder)
    monkeypatch.setattr(sources, "_download", None)
    assert source.file in fetch(folder, [source])


def test_damaged_file_is_downloaded_again(source, tmp_path):
    folder = tmp_path / "new"
    folder.mkdir()
    (folder / source.file).write_bytes(b"half a file")
    fetch(folder, [source])
    sources.check(folder / source.file, source)


def test_download_that_never_works(raw, tmp_path):
    damaged = raw / "damaged.gz"
    damaged.write_bytes((raw / "title.crew.tsv.gz").read_bytes()[:-9])
    with pytest.raises(DatasetError, match="Download it with a browser"):
        fetch(tmp_path / "new", [Source("x.tsv.gz", damaged.as_uri())])
    assert not list((tmp_path / "new").iterdir())


def test_archive_without_the_expected_files(tmp_path):
    archive = tmp_path / "ml-latest-small.zip"
    shutil.make_archive(str(archive.with_suffix("")), "zip", SAMPLE)
    with pytest.raises(DatasetError, match="ratings.csv is missing"):
        sources.check(archive, sources.SOURCES[0])


# --- Import into the database


def count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def test_import_can_be_repeated(db, result):
    run_import(db, result, replace_external_ratings=True)
    first = [count(db, model) for model in (Title, TitlePerson, ExternalRating)]
    assert first == [7, 18, 5]
    run_import(db, result, replace_external_ratings=True)
    assert [count(db, model) for model in (Title, TitlePerson, ExternalRating)] == first


def test_real_data_replaces_only_the_sample_ratings(client, db, login, result):
    """Accounts, ratings and lists of our own users survive the change to real data."""
    run_import(db, SAMPLE)
    ana = login("ana")
    matrix = client.get("/titles/search", params={"q": "Matrix"}).json()["items"][0]["id"]
    client.post("/ratings", json={"title_id": matrix, "score": 9}, headers=ana)
    client.post("/favorites", json={"title_id": matrix}, headers=ana)
    client.post("/watchlist", json={"title_id": matrix}, headers=ana)
    own = (User, Rating, Favorite, WatchlistItem)
    before = [count(db, model) for model in own]
    sample_ratings = count(db, ExternalRating)

    run_import(db, result, replace_external_ratings=True)

    assert [count(db, model) for model in own] == before == [1, 1, 1, 1]
    assert client.get(f"/ratings/{matrix}", headers=ana).json()["score"] == 9
    account = {"username": "ana@example.com", "password": "password123"}
    assert client.post("/auth/login", data=account).status_code == 200
    # The random ratings are gone, although their users have the same numbers.
    assert sample_ratings > 5
    assert count(db, ExternalRating) == 5
    assert set(load_interactions(db)["user"]) == {"movielens:1", "movielens:2", "movielens:3"}
    # Titles of the sample stay, because somebody may have rated them. MovieLens ids that
    # the sample gave to other titles have moved.
    assert count(db, Title) == 30 + 7
    owner = select(Title.imdb_id).where(Title.movielens_id == 1)
    assert db.scalars(owner).all() == ["tt0000101"]


def test_without_the_option_no_rating_is_removed(db, result):
    run_import(db, SAMPLE)
    before = count(db, ExternalRating)
    run_import(db, result)
    assert count(db, ExternalRating) == before + 5


def test_recommendations_work_with_the_result(db, result):
    run_import(db, result)
    model = ContentModel(load_catalogue(db))
    assert model.shape[0] == 7
    # Same actor, and the reason says so.
    first = model.similar_titles("tt0000201", 5)[0]
    assert (first.imdb_id, first.reason) == ("tt0000101", "Also stars Mathieu Actor")
    liked = UserProfile(1, {"tt12345678": 9})
    assert model.recommend_for_user(liked, 5)[0].reason == "Because you liked Big Series"


# --- The report about the data in the database


def run_report(db, monkeypatch, summary: Path, output: Path) -> int:
    monkeypatch.setattr(report_dataset, "SessionLocal", lambda: nullcontext(db))
    options = ["report_dataset", "--summary", str(summary), "--output", str(output)]
    monkeypatch.setattr(sys, "argv", options)
    return report_dataset.main()


def test_report_counts_what_is_in_the_database(db, result, monkeypatch, tmp_path):
    run_import(db, result)
    assert run_report(db, monkeypatch, result / "summary.json", tmp_path / "report") == 0
    data = json.loads((tmp_path / "report" / "statistics.json").read_text(encoding="utf-8"))
    titles, ratings = (
        pd.read_csv(result / "titles.csv"),
        pd.read_csv(result / "external_ratings.csv"),
    )
    assert data["titles"]["total"] == len(titles) == count(db, Title)
    assert data["titles"]["series"] == (titles["title_type"] == "series").sum()
    assert data["ratings"]["ratings"] == len(ratings)
    assert data["ratings"]["users"] == ratings["external_user_id"].nunique()
    assert sum(data["ratings"]["scores"].values()) == len(ratings)
    assert data["missing"]["overview"] == len(titles)  # the datasets have no descriptions
    assert data["missing"]["runtime_minutes"] == titles["runtime_minutes"].isna().sum()
    assert data["attention"] == []
    for name in ("catalogue.png", "ratings.png"):
        assert (tmp_path / "report" / name).read_bytes().startswith(b"\x89PNG")


def test_report_warns_when_database_and_files_differ(db, result, monkeypatch, tmp_path):
    run_import(db, Path("data/sample"))
    assert run_report(db, monkeypatch, result / "summary.json", tmp_path) == 0
    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Import again with --replace-external-ratings" in text


def test_report_without_titles(db, monkeypatch, tmp_path, capsys):
    assert run_report(db, monkeypatch, tmp_path / "missing.json", tmp_path) == 1
    assert "Import the dataset first" in capsys.readouterr().err
