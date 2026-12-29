"""Step 2, transform: merge IMDb and MovieLens into the CSV files of docs/csv_format.md.

Which titles are in the catalogue?

1. Every MovieLens movie that can be connected with IMDb, however unknown it is. Leaving
   out unpopular ones would make the evaluation easier than reality.
2. Films and series that many people rated on IMDb. MovieLens has almost no series and
   ends in 2018.

All metadata comes from IMDb, so that both groups are described in the same way.
"""

import json
from collections import Counter
from pathlib import Path

import pandas as pd

from scripts.dataset import imdb, movielens
from scripts.dataset.sources import DatasetError, read_manifest

# Votes that a title without MovieLens ratings needs. Series get fewer votes than films.
MIN_MOVIE_VOTES = 25_000
MIN_SERIES_VOTES = 10_000

# What IMDb calls it -> what we call it. Games and single episodes are left out.
TITLE_TYPES = {
    "movie": "movie",
    "tvMovie": "movie",
    "tvSeries": "series",
    "tvMiniSeries": "series",
}
# MovieLens users rated these as films, so they are kept there. Some films are an "episode"
# for IMDb, because television showed them in a series: "Enron: The Smartest Guys in the Room".
MOVIELENS_TYPES = TITLE_TYPES | {
    "video": "movie",
    "short": "movie",
    "tvShort": "movie",
    "tvSpecial": "movie",
    "tvEpisode": "movie",
}

# Used only when IMDb has no genres. IMDb names are the standard.
MOVIELENS_GENRES = {"Children": "Family", "IMAX": None, "(no genres listed)": None}

ACTORS = ("actor", "actress")
MAX_PEOPLE = 10  # for each role of a title

TITLE_COLUMNS = [
    *("imdb_id", "title_type", "name", "original_name", "start_year", "end_year"),
    *("runtime_minutes", "genres", "external_rating", "external_votes"),
    *("movielens_id", "tmdb_id", "overview", "poster_url"),
]


def resolve_duplicates(movies: pd.DataFrame, ratings: pd.DataFrame, excluded: list) -> dict:
    """Some MovieLens movies are entered twice. Returns movielens_id -> id to use instead.

    The entry with more ratings stays, and the ratings of the other one move to it.
    """
    count = ratings["movielens_id"].value_counts()
    ordered = movies.dropna(subset="imdb_id").assign(
        ratings=lambda table: table["movielens_id"].map(count).fillna(0)
    )
    ordered = ordered.sort_values(["ratings", "movielens_id"], ascending=[False, True])
    main = ordered.drop_duplicates("imdb_id").set_index("imdb_id")["movielens_id"]
    replaced = {}
    for row in ordered.itertuples():
        if main[row.imdb_id] != row.movielens_id:
            replaced[row.movielens_id] = int(main[row.imdb_id])
            detail = f"ratings moved to movie {main[row.imdb_id]}"
            excluded.append(
                (row.movielens_id, row.movielens_name, row.imdb_id, "entered twice", detail)
            )
    return replaced


def choose_titles(
    basics: pd.DataFrame,
    votes: pd.DataFrame,
    movies: pd.DataFrame,
    min_movie_votes: int,
    min_series_votes: int,
    excluded: list,
    problems: Counter,
) -> pd.DataFrame:
    titles = imdb.clean_titles(basics, problems).set_index("tconst")
    titles = titles.join(votes)
    titles["numVotes"] = titles["numVotes"].fillna(0).astype(int)

    linked = movies.dropna(subset="imdb_id").set_index("imdb_id")
    is_linked = titles.index.isin(linked.index)
    types = titles["titleType"]
    titles["title_type"] = types.map(TITLE_TYPES).where(~is_linked, types.map(MOVIELENS_TYPES))

    # MovieLens: keep whatever can be used, and say why something cannot.
    for row in movies.itertuples():
        if pd.isna(row.imdb_id):
            reason = "links.csv has no IMDb id"
        elif row.imdb_id not in titles.index:
            reason = "IMDb does not have this id any more"
        elif pd.isna(titles.at[row.imdb_id, "title_type"]):
            reason = f"IMDb type {titles.at[row.imdb_id, 'titleType']} is not a film or series"
        elif pd.isna(titles.at[row.imdb_id, "name"]):
            reason = "no name"
        else:
            continue
        excluded.append((row.movielens_id, row.movielens_name, row.imdb_id, reason, None))

    # Only IMDb: popular enough and with the metadata that recommendations need.
    needed = titles["title_type"].map({"movie": min_movie_votes, "series": min_series_votes})
    popular = titles["numVotes"] >= needed.astype(float)
    complete = titles["genres"].notna() & titles["start_year"].notna() & (titles["isAdult"] == "0")
    problems["popular IMDb titles without genres or year, or for adults"] += int(
        (~is_linked & popular & ~complete).sum()
    )
    usable = titles["title_type"].notna() & titles["name"].notna()
    titles = titles[usable & (is_linked | (popular & complete))].copy()

    titles["movielens_id"] = linked["movielens_id"].reindex(titles.index).astype("Int64")
    titles["tmdb_id"] = linked["tmdb_id"].reindex(titles.index)

    def genres_from_movielens(value: object) -> str | None:
        names = [] if pd.isna(value) else str(value).split("|")
        known = [MOVIELENS_GENRES.get(name, name) for name in names]
        return "|".join(name for name in known if name) or None

    fallback = linked["movielens_genres"].map(genres_from_movielens).reindex(titles.index)
    from_imdb = titles["genres"].str.replace(",", "|", regex=False)
    problems["genres taken from MovieLens"] += int((from_imdb.isna() & fallback.notna()).sum())
    titles["genres"] = from_imdb.fillna(fallback)

    titles["end_year"] = titles["end_year"].where(titles["title_type"] == "series")
    titles = titles.rename(columns={"averageRating": "external_rating", "numVotes": "votes"})
    titles["external_votes"] = titles["votes"].where(titles["external_rating"].notna(), 0)
    # IMDb has no descriptions and no pictures in its datasets, so these stay empty.
    titles["overview"] = titles["poster_url"] = None
    return titles.rename_axis("imdb_id").reset_index()[TITLE_COLUMNS]


def join_characters(names: pd.Series) -> str | None:
    """'Father' and 'Son' become 'Father / Son'. The order stays, repetitions disappear."""
    return " / ".join(dict.fromkeys(names.dropna()))[: imdb.MAX_NAME] or None


def build_credits(raw: Path, title_ids: set[str], problems: Counter) -> pd.DataFrame:
    """Actors from title.principals, directors and writers from title.crew."""
    cast = imdb.read_rows(
        raw / "title.principals.tsv.gz",
        ["tconst", "ordering", "nconst", "category", "characters"],
        keep=title_ids,
    )
    problems["broken lines"] += cast.attrs["broken_lines"]
    cast = cast[cast["category"].isin(ACTORS)]
    actors = pd.DataFrame(
        {
            "title_imdb_id": cast["tconst"],
            "person_imdb_id": cast["nconst"],
            "role": "actor",
            "character_name": cast["characters"].map(imdb.read_characters, na_action="ignore"),
            "position": pd.to_numeric(cast["ordering"], errors="coerce"),
        }
    )

    crew = imdb.read_rows(
        raw / "title.crew.tsv.gz", ["tconst", "directors", "writers"], keep=title_ids
    )
    problems["broken lines"] += crew.attrs["broken_lines"]
    parts = [actors]
    for column, role in (("directors", "director"), ("writers", "writer")):
        people = crew.dropna(subset=column).set_index("tconst")[column].str.split(",").explode()
        part = people.rename("person_imdb_id").rename_axis("title_imdb_id").reset_index()
        part["position"] = part.groupby("title_imdb_id").cumcount()
        parts.append(part.assign(role=role, character_name=None))

    credits = pd.concat(parts, ignore_index=True)
    key = ["title_imdb_id", "person_imdb_id", "role"]
    credits = credits.sort_values(["title_imdb_id", "role", "position"], kind="stable")
    # IMDb has one line for each character, so an actor can be there several times.
    unique = credits.drop_duplicates(key).copy()
    repeated = credits[credits.duplicated(key, keep=False)]
    problems["lines of a person with several characters, joined"] += len(credits) - len(unique)
    if len(repeated):
        joined = repeated.groupby(key)["character_name"].agg(join_characters)
        rows = pd.MultiIndex.from_frame(unique[key])
        several = rows.isin(joined.index)
        unique.loc[several, "character_name"] = joined.reindex(rows[several]).to_numpy()
    order = unique.groupby(["title_imdb_id", "role"]).cumcount() + 1
    problems[f"credits after the first {MAX_PEOPLE} of a role"] += int((order > MAX_PEOPLE).sum())
    unique = unique.assign(billing_order=order)[order <= MAX_PEOPLE]
    return unique[[*key, "character_name", "billing_order"]]


def build_persons(raw: Path, person_ids: set[str], problems: Counter) -> pd.DataFrame:
    names = imdb.read_rows(
        raw / "name.basics.tsv.gz", ["nconst", "primaryName", "birthYear"], keep=person_ids
    )
    problems["broken lines"] += names.attrs["broken_lines"]
    names = names.drop_duplicates("nconst")
    persons = pd.DataFrame(
        {
            "imdb_id": names["nconst"],
            "name": names["primaryName"].str.strip().str[:200],
            "birth_year": imdb.whole_numbers(names["birthYear"], range(1, 2101)),
        }
    )
    return persons[persons["name"].notna() & (persons["name"] != "")].sort_values("imdb_id")


def build_ratings(
    ratings: pd.DataFrame, titles: pd.DataFrame, replaced: dict, problems: Counter
) -> pd.DataFrame:
    """One rating per person and title. Ratings of missing titles are left out."""
    imdb_ids = titles.dropna(subset="movielens_id").set_index("movielens_id")["imdb_id"]
    table = ratings.assign(movielens_id=ratings["movielens_id"].replace(replaced))
    table["title_imdb_id"] = table["movielens_id"].map(imdb_ids.to_dict())
    problems["ratings of titles that are not in the catalogue"] += int(
        table["title_imdb_id"].isna().sum()
    )
    table = table.dropna(subset="title_imdb_id")
    # Somebody can have rated both entries of a movie. The newest opinion counts.
    unique = table.sort_values("rated_at", kind="stable").drop_duplicates(
        ["user", "title_imdb_id"], keep="last"
    )
    problems["repeated ratings"] += len(table) - len(unique)
    unique = unique.sort_values(["user", "rated_at", "title_imdb_id"])
    return pd.DataFrame(
        {
            "source": movielens.SOURCE,
            "external_user_id": unique["user"],
            "title_imdb_id": unique["title_imdb_id"],
            "score": unique["score"],
            "rated_at": unique["rated_at"].dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
    )


def build(
    raw: Path,
    output: Path,
    min_movie_votes: int = MIN_MOVIE_VOTES,
    min_series_votes: int = MIN_SERIES_VOTES,
) -> dict:
    """Write the CSV files and summary.json. Returns the summary."""
    problems: Counter = Counter()
    excluded: list[tuple] = []

    print("MovieLens ...", flush=True)
    archive = raw / "ml-latest-small.zip"
    all_movies = movielens.read_movies(archive)
    all_ratings = movielens.read_ratings(archive, problems)
    replaced = resolve_duplicates(all_movies, all_ratings, excluded)
    movies = all_movies[~all_movies["movielens_id"].isin(replaced)]

    print("IMDb votes ...", flush=True)
    votes = imdb.read_votes(raw / "title.ratings.tsv.gz")
    popular = votes.index[votes["numVotes"] >= min(min_movie_votes, min_series_votes)]
    wanted = set(movies["imdb_id"].dropna()) | set(popular)

    print("IMDb titles ...", flush=True)
    basics = imdb.read_rows(
        raw / "title.basics.tsv.gz",
        [
            *("tconst", "titleType", "primaryTitle", "originalTitle", "isAdult"),
            *("startYear", "endYear", "runtimeMinutes", "genres"),
        ],
        keep=wanted,
    )
    problems["broken lines"] += basics.attrs["broken_lines"]
    titles = choose_titles(
        basics, votes, movies, min_movie_votes, min_series_votes, excluded, problems
    )
    if titles.empty:
        raise DatasetError("No title is left. Are the files in the folder the right ones?")

    print("IMDb credits, the largest file, a few minutes ...", flush=True)
    credits = build_credits(raw, set(titles["imdb_id"]), problems)
    print("IMDb names ...", flush=True)
    persons = build_persons(raw, set(credits["person_imdb_id"]), problems)
    known = credits["person_imdb_id"].isin(persons["imdb_id"])
    problems["credits of people without a name"] += int((~known).sum())
    credits = credits[known]
    ratings = build_ratings(all_ratings, titles, replaced, problems)

    from_movielens = titles["movielens_id"].notna()
    # An entry that was merged with its double is matched as well.
    matched = all_movies["movielens_id"].replace(replaced).isin(titles["movielens_id"].dropna())
    reasons = Counter(reason for *_, reason, _ in excluded)
    summary = {
        "sources": read_manifest(raw),
        "rules": {
            "min_movie_votes": min_movie_votes,
            "min_series_votes": min_series_votes,
            "max_people_per_role": MAX_PEOPLE,
        },
        "movielens": {
            "movies": len(all_movies),
            "ratings": len(all_ratings) + problems["invalid ratings"],
            "users": int(all_ratings["user"].nunique()),
            "matched_movies": int(matched.sum()),
            "match_rate": round(float(matched.mean()), 4),
            "ratings_kept": round(len(ratings) / len(all_ratings), 4),
            "excluded_movies": dict(reasons),
            "matched_by_imdb_type": basics.drop_duplicates("tconst")
            .set_index("tconst")["titleType"]
            .reindex(titles.loc[from_movielens, "imdb_id"])
            .value_counts()
            .to_dict(),
        },
        "catalogue": {
            "titles": len(titles),
            "from_movielens": int(from_movielens.sum()),
            "only_imdb_movies": int((~from_movielens & (titles["title_type"] == "movie")).sum()),
            "only_imdb_series": int((~from_movielens & (titles["title_type"] == "series")).sum()),
            "persons": len(persons),
            "credits": len(credits),
            "ratings": len(ratings),
        },
        "cleaning": {name: count for name, count in sorted(problems.items())},
    }

    tables = {
        "titles.csv": titles.sort_values("imdb_id"),
        "persons.csv": persons,
        "title_persons.csv": credits,
        "external_ratings.csv": ratings,
        "excluded_movielens.csv": pd.DataFrame(
            excluded, columns=["movielens_id", "movielens_name", "imdb_id", "reason", "detail"]
        ).sort_values("movielens_id"),
    }
    files = {name: table.to_csv(index=False, lineterminator="\n") for name, table in tables.items()}
    files["summary.json"] = json.dumps(summary, indent=2)
    # First under another name: a problem in the middle never leaves half a dataset.
    output.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (output / f"{name}.part").write_text(text, encoding="utf-8", newline="\n")
    for name in files:
        (output / f"{name}.part").replace(output / name)
    return summary
