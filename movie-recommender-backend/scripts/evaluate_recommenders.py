"""Compare the recommendation algorithms on the MovieLens ratings in the database.

    python -m scripts.evaluate_recommenders
    python -m scripts.evaluate_recommenders --validation    # while changing an algorithm

Writes to data/evaluation: report.md, results.csv, cold_start.csv, two charts, and the
split itself, so that other programs can use exactly the same one. The same data, options
and seed give the same results, except for the execution time.

The method is explained in docs/RECOMMENDATION_EVALUATION_REPORT.md.
"""

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

import pandas as pd
from matplotlib.figure import Figure

from app.core.database import SessionLocal
from app.recommenders.base import Recommender
from app.recommenders.catalogue import load_catalogue
from app.recommenders.content_based import ContentModel
from app.recommenders.evaluation import (
    MIN_RATINGS,
    RELEVANT_FROM,
    Evaluation,
    PopularityBaseline,
    WithFallback,
    all_ratings,
    chosen_genres,
    difference,
    evaluate,
    first_ratings,
    load_interactions,
    most_rated_in_training,
    popular_in_training,
    popular_on_imdb,
    precision_of_guessing,
    split_ratings,
    taste_at_equal_popularity,
    why_not_conclusive,
)
from scripts.charts import COLORS, MUTED, save, style

# To compare one more algorithm, add a line. An algorithm that learns from ratings
# must learn only from `train`, otherwise it has already seen the answers.
ALGORITHMS: dict[str, Callable[[pd.DataFrame, pd.DataFrame], Recommender]] = {
    "Content-based": lambda catalogue, train: ContentModel(catalogue),
    "Popularity (training)": lambda catalogue, train: PopularityBaseline(
        popular_in_training(train)
    ),
    "Most rated (training)": lambda catalogue, train: PopularityBaseline(
        most_rated_in_training(train)
    ),
    "Popularity (IMDb)": lambda catalogue, train: PopularityBaseline(popular_on_imdb(catalogue)),
}
# The others are compared with this one, on ratings that they were allowed to know.
MAIN, BASELINE = "Content-based", "Popularity (training)"

MEASURES = {"precision": "Precision", "recall": "Recall", "f1": "F1", "ndcg": "NDCG"}
FIRST_RATINGS = (0, 1, 3, 5, 10, 20)


def markdown(rows: list[list[str]], header: list[str]) -> str:
    lines = [header, ["---"] + ["---:"] * (len(header) - 1), *rows]
    return "\n".join(f"| {' | '.join(line)} |" for line in lines)


def to_table(results: dict[str, Evaluation], column: str) -> pd.DataFrame:
    parts = []
    for name, result in results.items():
        part = result.table.copy()
        part.insert(0, column, name)
        part["ms_per_call"] = result.milliseconds
        parts.append(part)
    return pd.concat(parts).sort_values("k", kind="stable").reset_index(drop=True)


def results_markdown(table: pd.DataFrame, column: str) -> str:
    header = [column.replace("_", " ").capitalize(), "K", "Precision@K", "Recall@K", "F1@K"]
    header += ["NDCG@K", "Coverage", "Ratings of a shown title", "ms per call"]
    rows = []
    for row in table.to_dict("records"):
        cells = [str(row[column]), str(row["k"])] + [f"{row[name]:.4f}" for name in MEASURES]
        cells += [f"{row['coverage']:.1%}", f"{row['known']:.0f}", f"{row['ms_per_call']:.2f}"]
        rows.append(cells)
    return markdown(rows, header)


def differences_markdown(results: dict[str, Evaluation], k: int) -> str:
    rows = []
    for name, result in results.items():
        if name == MAIN:
            continue
        cells = [name]
        for measure in MEASURES:
            gap, half = difference(results[MAIN], result, measure, k)
            clear = "" if abs(gap) > half else " (can be chance)"
            cells.append(f"{gap:+.4f} ± {half:.4f}{clear}")
        rows.append(cells)
    return markdown(rows, [f"{MAIN} minus", *(f"{name}@{k}" for name in MEASURES.values())])


def taste_markdown(taste: dict[str, tuple[float, float]]) -> str:
    rows = [[name, f"{share:.1%} ± {half:.1%}"] for name, (share, half) in taste.items()]
    return markdown(rows, ["Algorithm", "Right choice"])


def draw_results(
    table: pd.DataFrame,
    taste: dict[str, tuple[float, float]],
    path: Path,
    note: str,
    warning: str,
) -> None:
    names = list(dict.fromkeys(table["algorithm"]))
    ks = sorted(table["k"].unique())
    figure = Figure(figsize=(14, 8.4))
    grid = figure.add_gridspec(2, 12)

    def bars(axis, groups: list[str], values: dict[str, list[float]], form: str) -> None:
        width = 0.84 / len(names)
        for number, name in enumerate(names):
            shift = (number - (len(names) - 1) / 2) * width
            places = [group + shift for group in range(len(groups))]
            color = COLORS[number % len(COLORS)]
            drawn = axis.bar(places, values[name], width * 0.92, color=color, label=name)
            axis.bar_label(drawn, fmt=form, padding=2, fontsize=8, color=MUTED)
        axis.set_xticks(range(len(groups)), groups)
        axis.margins(y=0.12)

    highest = table[list(MEASURES)].to_numpy().max() or 1
    first = None
    for number, k in enumerate(ks):
        axis = figure.add_subplot(grid[0, number * 6 : number * 6 + 6])
        rows = table[table["k"] == k].set_index("algorithm")
        values = {name: rows.loc[name, list(MEASURES)].tolist() for name in names}
        bars(axis, list(MEASURES.values()), values, "%.3f")
        axis.set_ylim(0, highest * 1.15)  # the same scale, so the charts can be compared
        style(axis, f"Quality of the first {k}")
        first = first or axis

    by_name = {name: table[table["algorithm"] == name].sort_values("k") for name in names}
    labels = [f"K = {k}" for k in ks]
    panels = [
        ("Coverage: titles ever shown (%)", labels, "coverage", 100, "%.1f"),
        ("Ratings of a shown title (median)", labels, "known", 1, "%.0f"),
        ("Time of one call (ms, median)", ["any K"], "ms_per_call", 1, "%.2f"),
    ]
    for number, (title, groups, column, factor, form) in enumerate(panels):
        axis = figure.add_subplot(grid[1, number * 3 : number * 3 + 3])
        values = {
            name: (rows[column] * factor).tolist()[: len(groups)] for name, rows in by_name.items()
        }
        bars(axis, groups, values, form)
        style(axis, title)

    axis = figure.add_subplot(grid[1, 9:])
    bars(axis, ["dashed line: guessing"], {name: [taste[name][0] * 100] for name in names}, "%.1f")
    axis.axhline(50, color=MUTED, linewidth=1, linestyle="--")
    style(axis, "Right at equal popularity (%)")

    handles, labels = first.get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper left", ncols=len(names), frameon=False)
    save(figure, path, note, warning, top=0.95)


def draw_cold_start(
    table: pd.DataFrame, limits: dict[str, float], path: Path, note: str, warning: str
) -> None:
    """How fast does the algorithm learn what a new user likes?"""
    rows = table[(table["k"] == 10) & table["profile"].str.startswith("ratings: ")]
    counts = [name.removeprefix("ratings: ") for name in rows["profile"]]
    figure = Figure(figsize=(8.5, 4.6))
    axis = figure.subplots()
    axis.plot(
        range(len(rows)), rows["ndcg"], "o-", color=COLORS[0], linewidth=2, label="The application"
    )
    for place, value in enumerate(rows["ndcg"]):
        axis.annotate(
            *(f"{value:.3f}", (place, value)),
            xytext=(0, 8),
            textcoords="offset points",
            ha="center",
            color=MUTED,
        )
    for number, (name, value) in enumerate(limits.items(), 1):
        axis.axhline(value, color=COLORS[number], linewidth=2, linestyle="--", label=name)
    axis.set_xticks(range(len(rows)), counts)
    axis.set_xlabel("Ratings that the algorithm knows, the oldest ones of each user")
    axis.set_ylim(0, max(rows["ndcg"].max(), *limits.values()) * 1.45)
    style(axis, "New users: NDCG@10 after the first ratings")
    axis.legend(frameon=False, loc="upper right", ncols=2)
    save(figure, path, note, warning)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare the recommendation algorithms")
    parser.add_argument("--test-share", type=float, default=0.2, help="hidden part of each user")
    parser.add_argument("--max-users", type=int, default=1000, help="random sample, 0 for all")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=Path("data/evaluation"))
    parser.add_argument(
        "--validation",
        action="store_true",
        help="hide ratings of the training part instead, and never look at the test part",
    )
    args = parser.parse_args()
    if not 0 < args.test_share < 1:
        parser.error("--test-share must be between 0 and 1")

    with SessionLocal() as db:
        catalogue, ratings = load_catalogue(db), load_interactions(db)
    # Only titles that people could rate. MovieLens has almost no TV series and nothing
    # after 2018, so every other title would count as a mistake.
    catalogue = catalogue[catalogue["imdb_id"].isin(ratings["imdb_id"])].reset_index(drop=True)

    train, test = split_ratings(ratings, args.test_share, args.seed)
    part = "test part"
    if args.validation:
        part = "VALIDATION part"
        train, test = split_ratings(train, args.test_share, args.seed)
    users = pd.Series(sorted(test["user"].unique()), dtype=object)
    if args.max_users and len(users) > args.max_users:
        chosen = users.sample(args.max_users, random_state=args.seed)
        test = test[test["user"].isin(chosen)]

    results: dict[str, Evaluation] = {}
    cold: dict[str, Evaluation] = {}
    taste: dict[str, tuple[float, float]] = {}
    titles = catalogue["imdb_id"].tolist()
    try:
        for name, build in ALGORITHMS.items():
            print(f"{name} ...", flush=True)
            algorithm = build(catalogue, train)
            results[name] = evaluate(algorithm, train, test, len(catalogue))
            taste[name] = taste_at_equal_popularity(algorithm, train, test, titles, args.seed)
        print("New users ...", flush=True)
        # Short lists are filled as in the application, otherwise a new user gets nothing.
        app = WithFallback(ContentModel(catalogue), popular_on_imdb(catalogue), catalogue)
        profiles = {f"ratings: {count}": first_ratings(count) for count in FIRST_RATINGS}
        profiles |= {"ratings: all": all_ratings, "3 genres (simulated)": chosen_genres(catalogue)}
        for name, profile in profiles.items():
            cold[name] = evaluate(app, train, test, len(catalogue), profile_of=profile)
    except ValueError as exc:
        print(f"Evaluation is not possible: {exc}.", file=sys.stderr)
        print("Import the ratings first, see docs/DATASET_TECHNICAL_REPORT.md.", file=sys.stderr)
        return 1

    evaluated = results[MAIN].users
    relevant = int((test["score"] >= RELEVANT_FROM).sum())
    problems = why_not_conclusive(evaluated, len(catalogue))
    warning = "TOO LITTLE DATA, NOT A RESULT" if problems else ""
    if args.validation:
        warning = warning or "VALIDATION, NOT THE FINAL RESULT"
    note = (
        f"{evaluated} users, {len(catalogue):,} candidate titles, {len(train):,} training ratings, "
        f"{len(test):,} hidden ratings ({part}), {relevant:,} of them relevant. Seed {args.seed}."
    )
    guessing = precision_of_guessing(train, test, len(catalogue))
    table, cold_table = to_table(results, "algorithm"), to_table(cold, "profile")
    table["right_at_equal_popularity"] = [taste[name][0] for name in table["algorithm"]]
    report = f"""# Evaluation of the recommendation algorithms

{note}

- Hidden: the newest {args.test_share:.0%} of the ratings of each user with at least {MIN_RATINGS}.
- Relevant: hidden and rated {RELEVANT_FROM} or more of 10, which is {RELEVANT_FROM / 2:g} stars.
- All numbers are averages over the users. "Ratings of a shown title" is the median number of
  training ratings: high means that mostly well-known titles are shown.
- Random titles would have a precision of {guessing:.4f}.

## Results

{results_markdown(table, "algorithm")}

## Is the difference more than chance?

Average difference per user with its 95% interval.

{differences_markdown(results, 10)}

## Does it know the taste of the user, apart from what is popular?

Every hidden liked title was compared with 20 unseen titles that have the same number of
training ratings. How often did the liked title get the higher score? 50% is guessing.

{taste_markdown(taste)}

## New users

What the application shows when it knows only the first ratings of a user. Short lists are
filled with popular titles. The genres are simulated, see the documentation.

{results_markdown(cold_table[cold_table["k"] == 10], "profile")}
"""
    if problems:
        report += (
            f"\n**These numbers must not be used for conclusions:** {'; '.join(problems)}. "
            "They only show that the program works.\n"
        )

    split = args.output / "split"
    split.mkdir(parents=True, exist_ok=True)
    train.to_csv(split / "train.csv", index=False)
    test.to_csv(split / "test.csv", index=False)
    catalogue[["imdb_id", "name"]].to_csv(split / "candidates.csv", index=False)
    table.to_csv(args.output / "results.csv", index=False)
    cold_table.to_csv(args.output / "cold_start.csv", index=False)
    (args.output / "report.md").write_text(report, encoding="utf-8")
    draw_results(table, taste, args.output / "results.png", note, warning)
    limits = {name: results[name].table.set_index("k")["ndcg"][10] for name in list(results)[1:]}
    draw_cold_start(cold_table, limits, args.output / "cold_start.png", note, warning)
    print(f"\n{report}\nSaved in {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
