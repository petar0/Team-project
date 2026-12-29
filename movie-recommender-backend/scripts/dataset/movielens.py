"""Step 2, transform: read MovieLens and connect it with IMDb.

The connection uses only the ids in links.csv. Names are never compared, because many
films share a name and MovieLens writes them differently ("Matrix, The (1999)").
"""

import zipfile
from collections import Counter
from pathlib import Path

import pandas as pd

from scripts.dataset.sources import MOVIELENS_FOLDER, DatasetError

SOURCE = "movielens"


def _read(path: Path, name: str, types: dict[str, type]) -> pd.DataFrame:
    """Read one file directly out of the archive. Nothing is unpacked to the disk."""
    try:
        with zipfile.ZipFile(path) as archive, archive.open(f"{MOVIELENS_FOLDER}/{name}") as file:
            table = pd.read_csv(file, dtype=types, encoding="utf-8")
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        raise DatasetError(f"{path.name}: cannot read {name} ({exc})") from exc
    except (ValueError, pd.errors.ParserError) as exc:
        raise DatasetError(f"{path.name}: {name} has unexpected values ({exc})") from exc
    if missing := set(types) - set(table.columns):
        raise DatasetError(f"{path.name}: {name} has no column {', '.join(sorted(missing))}")
    return table


def to_imdb_id(value: str | None) -> str | None:
    """'0114709', '114709' and '114709.0' become 'tt0114709'. Newer ids have 8 digits."""
    if value is None or value != value:  # NaN is not equal to itself
        return None
    digits = str(value).strip().removeprefix("tt").removesuffix(".0")
    if not digits.isdecimal() or int(digits) == 0:
        return None
    return f"tt{int(digits):07}"


def read_movies(path: Path) -> pd.DataFrame:
    """Columns movielens_id, movielens_name, movielens_genres, imdb_id and tmdb_id."""
    movies = _read(path, "movies.csv", {"movieId": int, "title": str, "genres": str})
    links = _read(path, "links.csv", {"movieId": int, "imdbId": str, "tmdbId": float})
    table = movies.drop_duplicates("movieId").merge(
        links.drop_duplicates("movieId"), on="movieId", how="left"
    )
    return pd.DataFrame(
        {
            "movielens_id": table["movieId"],
            "movielens_name": table["title"],
            "movielens_genres": table["genres"],
            "imdb_id": table["imdbId"].map(to_imdb_id, na_action=None).astype(object),
            "tmdb_id": table["tmdbId"].astype("Int64"),
        }
    )


def read_ratings(path: Path, problems: Counter) -> pd.DataFrame:
    """Columns user, movielens_id, score (1 to 10) and rated_at.

    MovieLens has half stars from 0.5 to 5. Doubled, they fit our scale exactly, so no
    information is lost.
    """
    table = _read(
        path, "ratings.csv", {"userId": int, "movieId": int, "rating": float, "timestamp": int}
    )
    doubled = table["rating"] * 2
    valid = doubled.between(1, 10) & (doubled % 1 == 0) & (table["userId"] >= 0)
    problems["invalid ratings"] += int((~valid).sum())
    table = table[valid]
    return pd.DataFrame(
        {
            "user": table["userId"],
            "movielens_id": table["movieId"],
            "score": doubled[valid].astype(int),
            "rated_at": pd.to_datetime(table["timestamp"], unit="s", utc=True),
        }
    )
