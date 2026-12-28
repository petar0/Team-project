"""How fast is the content-based model, and how much memory does it need?

    python -m scripts.benchmark_content_based
    python -m scripts.benchmark_content_based --sizes 1000 100000

The titles are INVENTED: random words, people and genres. They show how speed and memory
grow with the size of the catalogue, and nothing about the quality of recommendations.
That is the job of scripts/evaluate_recommenders.py with real ratings.

Writes benchmark.csv, benchmark.md and benchmark.png. The titles are always the same for
the same seed; the times depend on the computer.
"""

import argparse
import os
import platform
import tracemalloc
from collections.abc import Callable
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
import sklearn
from matplotlib.figure import Figure

from app.recommenders.base import UserProfile
from app.recommenders.content_based import ContentModel

SIZES = (1_000, 10_000, 25_000, 50_000)
REQUESTS = 50  # for each kind of request

GENRES = (
    "Drama Comedy Thriller Action Romance Crime Horror Documentary Adventure Sci-Fi Mystery "
    "Fantasy Animation Family Biography History Music War Sport Western"
).split()
VOCABULARY = 40_000


def _shares(count: int, power: float) -> np.ndarray:
    """Few things are common and most are rare, as with real words, actors and genres."""
    weights = 1 / np.arange(1, count + 1) ** power
    return weights / weights.sum()


def synthetic_catalogue(size: int, seed: int = 42) -> pd.DataFrame:
    """Invented titles with the columns of load_catalogue(). Some metadata is missing."""
    random = np.random.default_rng(seed)
    words = np.array([f"word{number}" for number in range(VOCABULARY)])
    people = np.array([f"nm{number:07} Person {number}" for number in range(size * 2)])
    word_shares, people_shares = _shares(VOCABULARY, 0.9), _shares(size * 2, 0.6)
    genre_shares = _shares(len(GENRES), 1.0)

    overviews = random.choice(words, (size, 40), p=word_shares)
    names = random.choice(words, (size, 3), p=word_shares)
    casts = random.choice(people, (size, 12), p=people_shares)
    years = 2026 - random.exponential(22, size).clip(max=120).astype(int)
    return pd.DataFrame(
        {
            "imdb_id": [f"tt{number:07}" for number in range(1, size + 1)],
            "title_type": np.where(random.random(size) < 0.2, "series", "movie"),
            "name": [" ".join(name) for name in names],
            "overview": [" ".join(o) if random.random() < 0.8 else None for o in overviews],
            "start_year": np.where(random.random(size) < 0.98, years, np.nan),
            "vote_count": random.integers(1, 10_000, size),
            "genres": [
                random.choice(GENRES, count, replace=False, p=genre_shares).tolist()
                for count in random.integers(0, 4, size)
            ],
            "directors": [cast[:1].tolist() for cast in casts],
            "writers": [cast[1:2].tolist() for cast in casts],
            "actors": [cast[2:].tolist() for cast in casts],
        }
    )


def measure(size: int, seed: int = 42) -> dict[str, float]:
    catalogue = synthetic_catalogue(size, seed)
    started = perf_counter()
    model = ContentModel(catalogue)
    build = perf_counter() - started

    # Built a second time to follow the memory, because that makes everything slower.
    tracemalloc.start()
    followed = ContentModel(catalogue)
    kept, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    del followed

    random = np.random.default_rng(seed)
    ids = catalogue["imdb_id"].to_numpy()

    def profile(ratings: int) -> UserProfile:
        chosen = random.choice(ids, ratings, replace=False)
        scores = random.integers(1, 11, ratings)
        return UserProfile(
            user_id=1,
            ratings={title: int(score) for title, score in zip(chosen, scores, strict=True)},
            preferred_genres=frozenset({"Drama", "Crime"}),
        )

    def milliseconds(request: Callable[[], object]) -> list[float]:
        times = []
        for _ in range(REQUESTS):
            started = perf_counter()
            request()
            times.append((perf_counter() - started) * 1000)
        return times

    similar = milliseconds(lambda: model.similar_titles(str(random.choice(ids)), 10))
    new_user = profile(0)
    genres = milliseconds(lambda: model.recommend_for_user(new_user, 10))
    active_user = profile(100)
    personal = milliseconds(lambda: model.recommend_for_user(active_user, 10))
    return {
        "titles": size,
        "features": model.shape[1],
        "build_s": build,
        "similar_ms": float(np.median(similar)),
        "similar_p95_ms": float(np.percentile(similar, 95)),
        "genres_ms": float(np.median(genres)),
        "personal_ms": float(np.median(personal)),
        "personal_p95_ms": float(np.percentile(personal, 95)),
        "model_mb": kept / 1e6,
        "build_peak_mb": peak / 1e6,
        "dense_mb": size * size * 4 / 1e6,
    }


def to_markdown(table: pd.DataFrame) -> str:
    lines = [
        "| Titles | Features | Build | Similar titles, median (p95) | Only genres "
        "| 100 ratings, median (p95) | Memory of the model | Peak while building "
        "| All similarities as a dense table |",
        "|---:" * 9 + "|",
    ]
    for row in table.itertuples():
        lines.append(
            f"| {row.titles:,} | {row.features:,} | {row.build_s:.2f} s "
            f"| {row.similar_ms:.1f} ms ({row.similar_p95_ms:.1f}) | {row.genres_ms:.1f} ms "
            f"| {row.personal_ms:.1f} ms ({row.personal_p95_ms:.1f}) | {row.model_mb:.0f} MB "
            f"| {row.build_peak_mb:.0f} MB | {row.dense_mb:,.0f} MB |"
        )
    return "\n".join(lines)


def draw(table: pd.DataFrame, path: Path) -> None:
    muted = "#666666"
    figure = Figure(figsize=(12, 4))
    build, latency, memory = figure.subplots(1, 3)
    panels = [
        (build, "Building the model (s)", {"build_s": ("Build", "#257de0")}),
        (
            latency,
            "One request (ms, median)",
            {
                "similar_ms": ("Similar titles", "#257de0"),
                "personal_ms": ("User with 100 ratings", "#f47230"),
            },
        ),
        (memory, "Memory of the model (MB)", {"model_mb": ("Model", "#257de0")}),
    ]
    thousands = table["titles"] / 1000
    for axis, title, lines in panels:
        for column, (label, color) in lines.items():
            axis.plot(thousands, table[column], "o-", color=color, linewidth=2, label=label)
            axis.annotate(
                f"{table[column].iloc[-1]:.1f}",
                (thousands.iloc[-1], table[column].iloc[-1]),
                xytext=(-4, 7),
                textcoords="offset points",
                ha="right",
                color=muted,
            )
        axis.set_title(title, loc="left", fontsize=11, fontweight="bold")
        axis.set_xlabel("Thousand titles", color=muted)
        axis.set_xticks(thousands)
        axis.set_ylim(0, table[list(lines)].to_numpy().max() * 1.2)
        axis.spines[["top", "right", "left"]].set_visible(False)
        axis.tick_params(length=0, colors=muted)
        axis.grid(axis="y", color="#e6e6e6", linewidth=0.8)
        if len(lines) > 1:
            axis.legend(frameon=False, loc="upper left")
    note = "Invented titles. Shows speed and memory, not the quality of recommendations."
    figure.text(0.012, 0.02, note, color=muted, fontsize=9)
    figure.tight_layout(rect=(0, 0.05, 1, 1))
    figure.savefig(path, dpi=150, facecolor="white")


def main() -> None:
    parser = argparse.ArgumentParser(description="Speed and memory with invented titles")
    parser.add_argument("--sizes", type=int, nargs="+", default=SIZES)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=Path("data/benchmark"))
    args = parser.parse_args()

    rows = []
    for size in sorted(args.sizes):
        print(f"{size:,} titles ...", flush=True)
        rows.append(measure(size, args.seed))
    table = pd.DataFrame(rows)

    report = (
        "# Speed and memory of the content-based model\n\n"
        "Measured with **invented titles**. This says nothing about the quality of "
        f"recommendations.\n\n{to_markdown(table)}\n\n"
        f"{REQUESTS} requests of each kind for 10 titles, without database and network. "
        f"Computer: {os.cpu_count()} CPU cores, {platform.system()} {platform.machine()}, "
        f"Python {platform.python_version()}, scikit-learn {sklearn.__version__}. "
        f"Seed {args.seed}.\n"
    )
    args.output.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.output / "benchmark.csv", index=False)
    (args.output / "benchmark.md").write_text(report, encoding="utf-8")
    draw(table, args.output / "benchmark.png")
    print(f"\n{report}\nSaved benchmark.csv, benchmark.md and benchmark.png in {args.output}")


if __name__ == "__main__":
    main()
