"""Step 1, extract: download the original files, check them and remember where they came from.

A file that is already in the folder and complete is not downloaded again, no matter if
this program or a browser put it there. manifest.json records address, size, checksum and
date of every file, because IMDb replaces its files every day.
"""

import gzip
import hashlib
import json
import zipfile
import zlib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen

ATTEMPTS = 3
TIMEOUT_SECONDS = 60
CHUNK = 1024 * 1024
PROGRESS_EVERY = 100 * CHUNK

MOVIELENS_FOLDER = "ml-latest-small"
MOVIELENS_FILES = ("links.csv", "movies.csv", "ratings.csv")


class DatasetError(Exception):
    """A file is missing, incomplete or not what we expect. The message tells what to do."""


@dataclass(frozen=True)
class Source:
    file: str
    url: str
    # The first line of an IMDb file must contain these columns.
    columns: tuple[str, ...] = ()


def _imdb(name: str, *columns: str) -> Source:
    return Source(f"{name}.tsv.gz", f"https://datasets.imdbws.com/{name}.tsv.gz", columns)


SOURCES = (
    Source(
        "ml-latest-small.zip",
        "https://files.grouplens.org/datasets/movielens/ml-latest-small.zip",
    ),
    _imdb("title.ratings", "tconst", "averageRating", "numVotes"),
    _imdb(
        "title.basics",
        *("tconst", "titleType", "primaryTitle", "originalTitle", "isAdult"),
        *("startYear", "endYear", "runtimeMinutes", "genres"),
    ),
    _imdb("title.crew", "tconst", "directors", "writers"),
    _imdb("title.principals", "tconst", "ordering", "nconst", "category", "characters"),
    _imdb("name.basics", "nconst", "primaryName", "birthYear"),
)


def check(path: Path, source: Source) -> None:
    """Read the whole file once. Both formats contain checksums, so damage is found here."""
    try:
        if path.suffix == ".zip":
            with zipfile.ZipFile(path) as archive:
                if damaged := archive.testzip():
                    raise DatasetError(f"{path.name}: {damaged} is damaged")
                missing = {f"{MOVIELENS_FOLDER}/{name}" for name in MOVIELENS_FILES}
                missing -= set(archive.namelist())
                if missing:
                    raise DatasetError(f"{path.name}: {', '.join(sorted(missing))} is missing")
            return
        with gzip.open(path) as file:
            header = file.readline().decode("utf-8").rstrip("\r\n").split("\t")
            if missing := [name for name in source.columns if name not in header]:
                raise DatasetError(f"{path.name}: missing columns {', '.join(missing)}")
            while file.read(CHUNK):
                pass
    except (OSError, EOFError, zlib.error, zipfile.BadZipFile, UnicodeDecodeError) as exc:
        raise DatasetError(f"{path.name} is incomplete or damaged ({exc})") from exc


def _sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _download(source: Source, target: Path) -> str | None:
    """Save under a temporary name first, so an interrupted download is never used."""
    part = target.with_name(target.name + ".part")
    request = Request(source.url, headers={"User-Agent": "CineMatch university project"})
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urlopen(request, timeout=TIMEOUT_SECONDS) as answer, part.open("wb") as file:
                size = int(answer.headers.get("Content-Length") or 0)
                done, shown = 0, 0
                while chunk := answer.read(CHUNK):
                    file.write(chunk)
                    done += len(chunk)
                    if done - shown >= PROGRESS_EVERY:
                        shown = done
                        percent = f" ({done / size:.0%})" if size else ""
                        print(f"  {source.file}: {done / 1e6:.0f} MB{percent}", flush=True)
                if size and done != size:
                    raise OSError(f"the connection ended after {done} of {size} bytes")
            check(part, source)
            part.replace(target)
            return answer.headers.get("Last-Modified")
        except (OSError, HTTPException, DatasetError) as exc:
            part.unlink(missing_ok=True)
            print(f"  {source.file}: attempt {attempt} of {ATTEMPTS} failed: {exc}", flush=True)
            last = exc
    raise DatasetError(
        f"Could not download {source.url} ({last}).\n"
        f"Download it with a browser, put it into {target.parent} and start again."
    )


def read_manifest(folder: Path) -> dict[str, dict]:
    path = folder / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def fetch(folder: Path, sources: Iterable[Source] = SOURCES, refresh: bool = False) -> dict:
    """Make sure that every file is there and complete. Returns the manifest."""
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {} if refresh else read_manifest(folder)
    for source in sources:
        path = folder / source.file
        known = manifest.get(source.file)
        if known and path.is_file() and path.stat().st_size == known["bytes"]:
            print(f"{source.file}: already there")
            continue

        published = None
        usable = path.is_file() and not refresh
        if usable:
            print(f"{source.file}: checking the existing file ...", flush=True)
            try:
                check(path, source)
            except DatasetError as exc:
                print(f"  {exc}, downloading it again")
                usable = False
        if not usable:
            print(f"{source.file}: downloading ...", flush=True)
            published = _download(source, path)
        modified = datetime.fromtimestamp(path.stat().st_mtime, UTC)
        manifest[source.file] = {
            "url": source.url,
            "bytes": path.stat().st_size,
            "sha256": _sha256(path),
            "downloaded_at": modified.isoformat(timespec="seconds"),
            "published": published,
        }
        # Saved after every file, so a later problem does not lose the earlier ones.
        temporary = folder / "manifest.json.part"
        temporary.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        temporary.replace(folder / "manifest.json")
    return manifest
