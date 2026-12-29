"""Small invented files in the format of IMDb and MovieLens, with every problem we know."""

import gzip
import zipfile
from pathlib import Path

N = "\\N"  # how IMDb writes an unknown value


def write_gz(path: Path, header: str, lines: list[tuple]) -> None:
    rows = [header.split(), *lines]
    text = "".join("\t".join(map(str, row)) + "\n" for row in rows)
    path.write_bytes(gzip.compress(text.encode("utf-8")))


BASICS = (
    "tconst titleType primaryTitle originalTitle isAdult startYear endYear runtimeMinutes genres"
)
TITLES = [
    ("tt0000101", "movie", "Amélie", "Le fabuleux destin", 0, 2001, N, 122, "Comedy,Romance"),
    ("tt0000102", "movie", 'The "None" Film', "None", 0, 1999, N, 100, "Drama"),
    ("tt0000103", "video", "Straight to Video", "Straight to Video", 0, 2003, N, N, N),
    ("tt0000104", "videoGame", "A Game", "A Game", 0, 2005, N, N, "Action"),
    ("tt0000105", "tvMiniSeries", "Rated Series", "Rated Series", 0, 2001, 2001, 600, "War"),
    ("tt0000106", "tvEpisode", "Film Shown on TV", "Film Shown on TV", 0, 2005, N, 90, "Crime"),
    # Only on IMDb
    ("tt0000201", "movie", "New Hit", "New Hit", 0, 2022, N, 110, "Action,Sci-Fi"),
    ("tt12345678", "tvSeries", "Big Series", "Big Series", 0, 2019, 2010, 99999, "Drama,Crime"),
    ("tt0000202", "movie", "Popular for Adults", "X", 1, 2020, N, 90, "Adult"),
    ("tt0000203", "movie", "No Genres", "No Genres", 0, 2020, N, 90, N),
    ("tt0000204", "tvEpisode", "Famous Episode", "Famous Episode", 0, 2013, N, 47, "Drama"),
    ("tt0000205", "movie", "Not Popular Enough", "Not", 0, 2020, N, 90, "Drama"),
    ("tt0000101", "movie", "Amélie again", "Amélie again", 0, 2001, N, 122, "Comedy"),
]
VOTES = [
    ("tt0000101", 8.3, 800000),
    ("tt0000102", 7.0, 50),
    ("tt0000105", 9.4, 500000),
    ("tt0000104", 8.8, 90000),
    ("tt0000201", 7.7, 30000),
    ("tt12345678", 8.9, 12000),
    ("tt0000202", 5.0, 99999),
    ("tt0000203", 6.0, 99999),
    ("tt0000204", 9.9, 99999),
    ("tt0000205", 6.0, 24999),
    ("tt0000999", 11.0, 5),
]
CREW = [
    ("tt0000101", "nm0000001", "nm0000001,nm0000002"),
    ("tt0000102", N, N),
    ("tt0000201", "nm0000003,nm0000003", N),
    ("tt12345678", "nm0000004", "nm0000099"),
]
PRINCIPALS = "tconst ordering nconst category job characters"
CAST = [
    ("tt0000101", 2, "nm0000012", "actor", N, '["Nino"]'),
    ("tt0000101", 1, "nm0000011", "actress", N, '["Amélie","Narrator"]'),
    ("tt0000101", 3, "nm0000011", "actress", N, '["Again"]'),
    ("tt0000101", 4, "nm0000001", "director", N, N),
    ("tt0000101", 5, "nm0000020", "self", N, '["Herself"]'),
    ("tt0000201", 1, "nm0000012", "actor", N, "not json"),
    *[("tt12345678", n, f"nm00001{n:02}", "actor", N, N) for n in range(1, 13)],
    ("tt0000205", 1, "nm0000012", "actor", N, N),
]
NAMES = [
    ("nm0000001", "Jean Director", 1953, N, "director", "tt0000101"),
    ("nm0000002", "Guy Writer", N, N, "writer", N),
    ("nm0000003", "Null", 1970, N, "director", N),
    ("nm0000004", "Šefa Čar", "unknown", N, "director", N),
    ("nm0000011", "Audrey Actress", 1976, N, "actress", N),
    ("nm0000012", "Mathieu Actor", 1967, N, "actor", N),
    *[(f"nm00001{n:02}", f"Actor {n}", N, N, "actor", N) for n in range(1, 13)],
    # nm0000099 is missing on purpose
]

MOVIES = """movieId,title,genres
1,"Fabulous Destiny, The (2001)",Comedy|Romance
2,None (1999),Drama
3,Straight to Video (2003),Children|IMAX
4,A Game (2005),Action
5,Rated Series (2001),War
6,No Link (1950),Drama
7,Gone from IMDb (1960),Drama
8,Amélie (2001),(no genres listed)
9,Never rated or linked (1970),Drama
10,Film Shown on TV (2005),Crime
"""
LINKS = """movieId,imdbId,tmdbId
1,0000101,194
2,0000102,
3,0000103,33
4,0000104,44
5,0000105,33
6,,66
7,0000107,77
8,0000101,194
10,0000106,
"""
RATINGS = """userId,movieId,rating,timestamp
1,1,4.0,1000000000
1,8,5.0,1100000000
1,2,0.5,1000000100
2,8,3.5,1000000200
2,1,2.5,1000000300
2,1,4.5,1000000400
2,3,3.0,1000000500
2,4,3.0,1000000600
2,7,3.0,1000000700
3,5,4.5,1000000800
3,1,9.0,1000000900
3,2,3.3,1000001000
"""


def write_movielens(folder: Path, **changes: str) -> None:
    files = {"movies": MOVIES, "links": LINKS, "ratings": RATINGS, "tags": "userId\n"} | changes
    with zipfile.ZipFile(folder / "ml-latest-small.zip", "w") as archive:
        for name, text in files.items():
            archive.writestr(f"ml-latest-small/{name}.csv", text)


def write_raw_files(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    write_gz(folder / "title.basics.tsv.gz", BASICS, TITLES)
    write_gz(folder / "title.ratings.tsv.gz", "tconst averageRating numVotes", VOTES)
    write_gz(folder / "title.crew.tsv.gz", "tconst directors writers", CREW)
    write_gz(folder / "title.principals.tsv.gz", PRINCIPALS, CAST)
    header = "nconst primaryName birthYear deathYear primaryProfession knownForTitles"
    write_gz(folder / "name.basics.tsv.gz", header, NAMES)
    write_movielens(folder)
