"""Find good weights for the features of the content-based algorithm.

    python -m scripts.tune_content_weights           # which feature matters, about 1 minute
    python -m scripts.tune_content_weights --grid    # also many combinations, about 10 minutes

It uses only the validation part: ratings that were hidden from the training part. The
test part stays unseen, otherwise the final result would be too good. The weights are not
changed automatically. Read the result and edit CONTENT_WEIGHTS in content_features.py.
"""

import argparse
import itertools
import sys
from collections.abc import Iterable, Mapping
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd
from matplotlib.figure import Figure

from app.core.database import SessionLocal
from app.recommenders.catalogue import load_catalogue
from app.recommenders.content_based import ContentModel
from app.recommenders.content_features import CONTENT_WEIGHTS, WEIGHTS
from app.recommenders.evaluation import (
    RELEVANT_FROM,
    evaluate,
    load_interactions,
    split_ratings,
    taste_at_equal_popularity,
    why_not_conclusive,
)
from scripts.charts import COLORS, MUTED, save, style
from scripts.evaluate_recommenders import markdown

Weights = Mapping[str, float]

# The values that were chosen by hand before there was any real data.
FIRST_GUESS = {
    "genres": 0.35,
    "overview": 0.20,
    "actors": 0.15,
    "directors": 0.10,
    "writers": 0.05,
    "name": 0.05,
    "title_type": 0.05,
    "start_year": 0.05,
}
GRID = {
    "genres": (0.05, 0.10, 0.20, 0.35),
    "actors": (0.10, 0.20, 0.30),
    "directors": (0.10, 0.15, 0.20),
    "writers": (0.05, 0.10, 0.15),
}


class WithoutReasons(ContentModel):
    """The same ranking, but faster: nobody reads the reasons here."""

    def _reasons(self, rows, *_) -> list[str]:
        return [""] * len(rows)


def measure(name: str, weights: Weights, catalogue, train, test) -> dict:
    """Quality with these weights. Only their proportions matter, so they may have any sum."""
    total = sum(weights.values())
    model = WithoutReasons(catalogue, {key: value / total for key, value in weights.items()})
    result = evaluate(model, train, test, len(catalogue), ks=(10,)).table.iloc[0]
    taste, half = taste_at_equal_popularity(model, train, test, catalogue["imdb_id"].tolist())
    found = {column: result[column] for column in ("precision", "recall", "ndcg", "coverage")}
    return {"weights": name, **weights, **found, "taste": taste, "taste_interval": half}


def ablation() -> dict[str, Weights]:
    """The current weights without one of the features, and with only one of them."""
    chosen = {"First guess": FIRST_GUESS, "Current weights": WEIGHTS}
    chosen |= {f"Without {name}": WEIGHTS | {name: 0.0} for name in WEIGHTS}
    nothing = dict.fromkeys(WEIGHTS, 0.0)
    return chosen | {f"Only {name}": nothing | {name: 1.0} for name in CONTENT_WEIGHTS}


def combinations() -> dict[str, Weights]:
    rows = [dict(zip(GRID, values, strict=True)) for values in itertools.product(*GRID.values())]
    return {str(number): WEIGHTS | row for number, row in enumerate(rows, 1)}


def run(chosen: dict[str, Weights], data: tuple) -> pd.DataFrame:
    """Several at the same time, one on each processor."""
    with ProcessPoolExecutor() as pool:
        jobs = [pool.submit(measure, name, weights, *data) for name, weights in chosen.items()]
        rows = []
        for number, job in enumerate(jobs, 1):
            rows.append(job.result())
            print(f"\r{number} of {len(jobs)}", end="", flush=True)
    print()
    return pd.DataFrame(rows)


def without_empty(table: pd.DataFrame, catalogue: pd.DataFrame) -> pd.DataFrame:
    """Leave out features that no title has, because their weight cannot be judged."""
    empty = [name for name in WEIGHTS if not catalogue[name].map(bool).any()]
    names = [f"{word} {name}" for word in ("Only", "Without") for name in empty]
    return table[~table["weights"].isin(names)]


def as_markdown(table: pd.DataFrame, columns: Iterable[str] = ()) -> str:
    rows = [
        [row["weights"], *(f"{row[column]:.2f}" for column in columns)]
        + [f"{row['ndcg']:.4f}", f"{row['precision']:.4f}", f"{row['coverage']:.1%}"]
        + [f"{row['taste']:.1%} ± {row['taste_interval']:.1%}"]
        for row in table.to_dict("records")
    ]
    header = ["Weights", *columns, "NDCG@10", "Precision@10", "Coverage@10"]
    return markdown(rows, [*header, "Right at equal popularity"])


def draw(table: pd.DataFrame, path: Path, note: str, warning: str) -> None:
    figure = Figure(figsize=(12, 0.32 * len(table) + 1.4))
    left, right = figure.subplots(1, 2, sharey=True)
    rows = table.iloc[::-1]
    special = {"First guess": COLORS[1], "Current weights": COLORS[0]}
    colors = [special.get(name, "#a9c8ee") for name in rows["weights"]]
    for axis, column, factor, form, title in (
        (left, "ndcg", 1, "%.4f", "NDCG@10"),
        (right, "taste", 100, "%.1f", "Right at equal popularity (%, 50 is guessing)"),
    ):
        bars = axis.barh(rows["weights"], rows[column] * factor, height=0.72, color=colors)
        axis.bar_label(bars, fmt=form, padding=3, fontsize=8, color=MUTED)
        style(axis, title, grid="x")
        axis.margins(x=0.12)
    right.set_xlim(left=50)  # 50% is guessing
    save(figure, path, note, warning, top=0.95)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare weights of the content features")
    parser.add_argument("--grid", action="store_true", help="also try many combinations")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=Path("data/evaluation"))
    args = parser.parse_args()

    with SessionLocal() as db:
        catalogue, ratings = load_catalogue(db), load_interactions(db)
    catalogue = catalogue[catalogue["imdb_id"].isin(ratings["imdb_id"])].reset_index(drop=True)
    train, _ = split_ratings(ratings, seed=args.seed)
    train, validation = split_ratings(train, seed=args.seed)
    if validation.empty:
        print("There are no ratings. Import them first, see README.md.", file=sys.stderr)
        return 1

    data = (catalogue, train, validation)
    features = without_empty(run(ablation(), data), catalogue)
    users = validation[validation["score"] >= RELEVANT_FROM]["user"].nunique()
    problems = why_not_conclusive(users, len(catalogue))
    warning = "TOO LITTLE DATA, NOT A RESULT" if problems else "VALIDATION, NOT THE FINAL RESULT"
    note = f"Validation part, {users} users, {len(catalogue):,} candidate titles. Seed {args.seed}."
    report = f"# Weights of the content features\n\n{note}\n\n{as_markdown(features)}\n"

    args.output.mkdir(parents=True, exist_ok=True)
    features.to_csv(args.output / "features.csv", index=False)
    draw(features, args.output / "features.png", note, warning)
    if args.grid:
        table = run(combinations(), data).sort_values("ndcg", ascending=False)
        table.to_csv(args.output / "weights_grid.csv", index=False)
        both = table["ndcg"].corr(table["taste"])
        report += (
            f"\n## The best of {len(table)} combinations\n\n"
            f"The correlation of the two measures is {both:.2f}.\n\n"
            f"{as_markdown(table.head(10), GRID)}\n\n## The worst\n\n"
            f"{as_markdown(table.tail(5), GRID)}\n"
        )
    if problems:
        report += f"\n**Do not use these numbers:** {'; '.join(problems)}.\n"
    (args.output / "weights.md").write_text(report, encoding="utf-8")
    print(f"\n{report}\nSaved in {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
