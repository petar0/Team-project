"""What is in the database? Counts, missing values and distributions of the dataset.

    python -m scripts.report_dataset

Writes report.md, statistics.json and two charts to data/dataset_report. The numbers come
from the database after the import. How MovieLens was matched with IMDb comes from
summary.json, which scripts.prepare_dataset saved. If both do not agree, the report says so.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models import (
    ExternalRating,
    Genre,
    Person,
    PersonRole,
    Title,
    TitleGenre,
    TitlePerson,
    TitleType,
)
from scripts.charts import COLORS, save, style

METADATA = {
    "genres": "Genres",
    "start_year": "Year",
    "runtime_minutes": "Runtime",
    "external_rating": "IMDb rating",
    "actor": "Actors",
    "director": "Directors",
    "writer": "Writers",
    "overview": "Description",
    "poster_url": "Poster",
}


def ratings_per_user(db: Session) -> list[int]:
    key = ExternalRating.source, ExternalRating.external_user_id
    counts = select(func.count()).select_from(ExternalRating).group_by(*key)
    return list(db.scalars(counts))


def load_titles(db: Session) -> pd.DataFrame:
    """One row for each title. The columns named like METADATA say if a value is there."""
    columns = [Title.id, Title.title_type, Title.start_year, Title.movielens_id]
    values = [Title.runtime_minutes, Title.external_rating, Title.overview, Title.poster_url]
    titles = pd.DataFrame(
        db.execute(select(*columns, *values)).all(),
        columns=[column.key for column in [*columns, *values]],
    ).set_index("id")
    present = pd.DataFrame(index=titles.index)
    for name in ("start_year", "runtime_minutes", "external_rating", "overview", "poster_url"):
        present[name] = titles[name].notna()
    present["genres"] = titles.index.isin(db.scalars(select(TitleGenre.title_id).distinct()).all())
    for role in PersonRole:
        has_role = select(TitlePerson.title_id).where(TitlePerson.role == role).distinct()
        present[role.value] = titles.index.isin(db.scalars(has_role).all())
    ratings = db.execute(
        select(ExternalRating.title_id, func.count()).group_by(ExternalRating.title_id)
    )
    counts = {title_id: count for title_id, count in ratings}
    return pd.DataFrame(
        {
            "type": [value.value for value in titles["title_type"]],
            "year": titles["start_year"],
            "movielens": titles["movielens_id"].notna(),
            "ratings": [counts.get(title_id, 0) for title_id in titles.index],
            **{name: present[name] for name in METADATA},
        },
        index=titles.index,
    )


def collect(db: Session, titles: pd.DataFrame) -> dict:
    def count(statement) -> int:
        return int(db.scalar(statement) or 0)

    def people(role: PersonRole) -> int:
        column = func.count(distinct(TitlePerson.person_id))
        return count(select(column).where(TitlePerson.role == role))

    def distribution(column, link) -> dict:
        rows = db.execute(select(column, func.count()).select_from(link).group_by(column))
        return {str(key): number for key, number in rows}

    users = count(select(func.count(distinct(ExternalRating.external_user_id))))
    ratings = count(select(func.count()).select_from(ExternalRating))
    rated = int((titles["ratings"] > 0).sum())
    per_user = ratings_per_user(db)
    genres = db.execute(
        select(Genre.name, func.count(TitleGenre.title_id))
        .join(TitleGenre, TitleGenre.genre_id == Genre.id)
        .group_by(Genre.name)
        .order_by(func.count(TitleGenre.title_id).desc(), Genre.name)
    )
    decades = (titles["year"].dropna() // 10 * 10).astype(int).value_counts().sort_index()
    cells = users * rated
    return {
        "titles": {
            "total": len(titles),
            "movies": int((titles["type"] == TitleType.MOVIE.value).sum()),
            "series": int((titles["type"] == TitleType.SERIES.value).sum()),
            "with_movielens_id": int(titles["movielens"].sum()),
            "with_ratings_of_persons": rated,
            "series_with_ratings_of_persons": int(
                ((titles["type"] == TitleType.SERIES.value) & (titles["ratings"] > 0)).sum()
            ),
        },
        "people": {
            "total": count(select(func.count()).select_from(Person)),
            "actors": people(PersonRole.ACTOR),
            "directors": people(PersonRole.DIRECTOR),
            "writers": people(PersonRole.WRITER),
            "credits": count(select(func.count()).select_from(TitlePerson)),
        },
        "ratings": {
            "users": users,
            "ratings": ratings,
            "per_user_median": float(np.median(per_user)) if per_user else 0,
            "per_user_min": min(per_user, default=0),
            "per_user_max": max(per_user, default=0),
            "per_rated_title_median": float(titles.loc[titles["ratings"] > 0, "ratings"].median())
            if rated
            else 0,
            "titles_with_one_rating": int((titles["ratings"] == 1).sum()),
            "sparsity": round(1 - ratings / cells, 5) if cells else None,
            "scores": {
                str(score): number
                for score, number in sorted(
                    (int(key), value)
                    for key, value in distribution(ExternalRating.score, ExternalRating).items()
                )
            },
        },
        "genres": {name: number for name, number in genres},
        "decades": {str(decade): int(number) for decade, number in decades.items()},
        "missing": {name: int((~titles[name]).sum()) for name in METADATA},
    }


def compare(statistics: dict, summary: dict | None) -> list[str]:
    """Differences between the database and the files that should be in it."""
    if summary is None:
        return ["summary.json was not found, so the matching with IMDb is not in this report"]
    expected, problems = summary["catalogue"], []
    if statistics["ratings"]["ratings"] != expected["ratings"]:
        problems.append(
            f"The database has {statistics['ratings']['ratings']:,} ratings of persons, the files "
            f"have {expected['ratings']:,}. Import again with --replace-external-ratings"
        )
    if (more := statistics["titles"]["total"] - expected["titles"]) != 0:
        problems.append(
            f"The database has {more:+,} titles compared with the files, for example titles of "
            "an earlier import"
        )
    return problems


def draw_catalogue(titles: pd.DataFrame, data: dict, summary: dict | None, path: Path) -> None:
    figure = Figure(figsize=(13, 9))
    grid = figure.add_gridspec(2, 2, height_ratios=[1, 1.5], width_ratios=[1, 1.15])

    axis = figure.add_subplot(grid[0, 0])
    groups = [("Movies", "movie"), ("TV series", "series")]
    left = np.zeros(2)
    for color, (label, chosen) in zip(
        COLORS,
        (("Rated in MovieLens", titles["ratings"] > 0), ("Only on IMDb", titles["ratings"] == 0)),
        strict=False,
    ):
        values = np.array([((titles["type"] == kind) & chosen).sum() for _, kind in groups])
        axis.barh([name for name, _ in groups], values, 0.55, left=left, color=color, label=label)
        left += values
    for place, total in enumerate(left):
        axis.annotate(f"{total:,.0f}", (total, place), xytext=(5, 0), textcoords="offset points",
                      va="center")  # fmt: skip
    axis.invert_yaxis()
    axis.margins(x=0.12)
    style(axis, "Titles, and whether MovieLens users rated them", grid="x")
    axis.legend(frameon=False, loc="lower right")

    axis = figure.add_subplot(grid[0, 1])
    if summary:
        matching = summary["movielens"]
        parts = {"In the catalogue": matching["matched_movies"]}
        parts |= {
            name: number
            for name, number in matching["excluded_movies"].items()
            if name != "entered twice"
        }
        colors = [COLORS[0]] + [COLORS[1]] * (len(parts) - 1)
        drawn = axis.barh(list(parts), list(parts.values()), 0.6, color=colors)
        axis.bar_label(drawn, fmt="{:,.0f}", padding=5)
        axis.invert_yaxis()
        axis.margins(x=0.12)
    style(axis, "What happened to the MovieLens movies", grid="x")

    axis = figure.add_subplot(grid[1, 0])
    names, numbers = list(data["genres"]), list(data["genres"].values())
    drawn = axis.barh(names, numbers, 0.7, color=COLORS[0])
    axis.bar_label(drawn, fmt="{:,.0f}", padding=4, fontsize=8)
    axis.invert_yaxis()
    axis.tick_params(labelsize=8.5)
    axis.margins(x=0.1, y=0.01)
    style(axis, "Titles for each genre (a title can have three)", grid="x")

    axis = figure.add_subplot(grid[1, 1])
    decades = list(data["decades"])
    drawn = axis.bar([f"{decade}s" for decade in decades], list(data["decades"].values()),
                     0.72, color=COLORS[0])  # fmt: skip
    axis.bar_label(drawn, fmt="{:,.0f}", padding=2, fontsize=8)
    axis.tick_params(axis="x", labelrotation=45)
    style(axis, "Titles for each decade")
    note = "Source: IMDb non-commercial datasets and MovieLens. Counted in the database."
    save(figure, path, note)


def draw_ratings(db: Session, titles: pd.DataFrame, data: dict, path: Path) -> None:
    figure = Figure(figsize=(13, 4.4))
    scores, users, movies = figure.subplots(1, 3)
    values = {int(score) / 2: number for score, number in data["ratings"]["scores"].items()}
    drawn = scores.bar([f"{stars:g}" for stars in values], list(values.values()), 0.75,
                       color=COLORS[0])  # fmt: skip
    scores.bar_label(drawn, fmt="{:,.0f}", padding=2, fontsize=8)
    scores.set_xlabel("Stars in MovieLens")
    style(scores, "Ratings")

    def histogram(axis, counts: list[int], title: str, label: str) -> None:
        # Every step is twice as wide as the one before, because most counts are small.
        edges = 2 ** np.arange(0, int(np.log2(max(counts))) + 2)
        numbers, _ = np.histogram(counts, edges)
        names = [f"{a}–{b - 1}" if b - a > 1 else f"{a}" for a, b in zip(edges, edges[1:],
                                                                      strict=False)]  # fmt: skip
        first = int(np.flatnonzero(numbers)[0])
        drawn = axis.bar(names[first:], numbers[first:], 0.75, color=COLORS[0])
        axis.bar_label(drawn, fmt="{:,.0f}", padding=2, fontsize=8)
        axis.tick_params(axis="x", labelrotation=45)
        axis.set_xlabel(label)
        style(axis, title)

    if data["ratings"]["ratings"]:
        histogram(users, ratings_per_user(db), "MovieLens users", "Ratings given by a user")
        rated = titles.loc[titles["ratings"] > 0, "ratings"].tolist()
        histogram(movies, rated, "Rated titles", "Ratings received by a title")
    save(figure, path, "Source: MovieLens ml-latest-small. Counted in the database.")


def to_markdown(data: dict, summary: dict | None, problems: list[str]) -> str:
    titles, people, ratings = data["titles"], data["people"], data["ratings"]

    def table(header: tuple[str, str], rows: dict) -> str:
        lines = [f"| {header[0]} | {header[1]} |", "|---|---:|"]
        for name, value in rows.items():
            lines.append(f"| {name} | {value:,} |" if isinstance(value, int) else
                         f"| {name} | {value} |")  # fmt: skip
        return "\n".join(lines)

    text = "# Data quality report\n\nCounted in the database after the import.\n\n"
    text += "".join(f"> **Attention:** {problem}.\n\n" for problem in problems)
    text += "## Catalogue\n\n" + table(
        ("", "Number"),
        {
            "Titles": titles["total"],
            "Movies": titles["movies"],
            "TV series": titles["series"],
            "Titles with a MovieLens id": titles["with_movielens_id"],
            "Titles rated by MovieLens users": titles["with_ratings_of_persons"],
            "TV series rated by MovieLens users": titles["series_with_ratings_of_persons"],
            "Genres": len(data["genres"]),
            "People": people["total"],
            "Actors": people["actors"],
            "Directors": people["directors"],
            "Writers": people["writers"],
            "Credits": people["credits"],
        },
    )
    sparsity = f"{ratings['sparsity']:.2%}" if ratings["sparsity"] is not None else "unknown"
    text += "\n\n## Ratings of single persons (MovieLens)\n\n" + table(
        ("", "Number"),
        {
            "Users": ratings["users"],
            "Ratings": ratings["ratings"],
            "Ratings of a user: median, lowest, highest": f"{ratings['per_user_median']:.0f}, "
            f"{ratings['per_user_min']:,}, {ratings['per_user_max']:,}",
            "Ratings of a rated title, median": f"{ratings['per_rated_title_median']:.0f}",
            "Titles with exactly one rating": ratings["titles_with_one_rating"],
            "Sparsity: empty cells of the table users × rated titles": sparsity,
        },
    )
    text += "\n\n## Missing metadata\n\n| | Titles without it | Part |\n|---|---:|---:|\n"
    for name, label in METADATA.items():
        missing = data["missing"][name]
        text += f"| {label} | {missing:,} | {missing / max(titles['total'], 1):.1%} |\n"
    if summary:
        matching = summary["movielens"]
        text += (
            f"\n## MovieLens and IMDb\n\n{matching['matched_movies']:,} of {matching['movies']:,} "
            f"MovieLens movies are in the catalogue (**{matching['match_rate']:.2%}**), with "
            f"{matching['ratings_kept']:.2%} of the ratings.\n\n"
        )
        text += table(("Left out or merged", "Movies"), matching["excluded_movies"])
        text += "\n\nEvery single one is in `data/real/excluded_movielens.csv`.\n\n"
        text += table(("Cleaning", "Number"), summary["cleaning"])
    text += "\n\n## Genres\n\n" + table(("Genre", "Titles"), data["genres"])
    text += "\n\n## Decades\n\n" + table(
        ("Decade", "Titles"), {f"{decade}s": n for decade, n in data["decades"].items()}
    )
    text += "\n\n## Ratings\n\n" + table(
        ("Stars", "Ratings"), {f"{int(s) / 2:g}": n for s, n in ratings["scores"].items()}
    )
    return text + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Report about the dataset in the database")
    parser.add_argument("--summary", type=Path, default=Path("data/real/summary.json"))
    parser.add_argument("--output", type=Path, default=Path("data/dataset_report"))
    args = parser.parse_args()

    summary = None
    if args.summary.is_file():
        summary = json.loads(args.summary.read_text(encoding="utf-8"))
    args.output.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        titles = load_titles(db)
        if titles.empty:
            print("The database has no titles. Import the dataset first.", file=sys.stderr)
            return 1
        data = collect(db, titles)
        draw_catalogue(titles, data, summary, args.output / "catalogue.png")
        draw_ratings(db, titles, data, args.output / "ratings.png")
    problems = compare(data, summary)
    data["attention"] = problems
    if summary:
        data["matching"] = summary["movielens"]
        data["cleaning"] = summary["cleaning"]
        data["sources"] = summary["sources"]
    report = to_markdown(data, summary, problems)
    (args.output / "report.md").write_text(report, encoding="utf-8")
    (args.output / "statistics.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(report)
    print(f"Saved in {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
