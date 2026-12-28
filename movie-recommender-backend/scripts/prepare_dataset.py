"""Make the real dataset out of IMDb and MovieLens.

    python -m scripts.prepare_dataset              # download what is missing, then build
    python -m scripts.prepare_dataset download     # only the downloads
    python -m scripts.prepare_dataset build        # only the CSV files, without internet

The original files go to data/raw, the result to data/real. Git ignores both. The result
has the format of docs/csv_format.md and is imported with scripts.import_csv. Everything is
explained in docs/DATASET_TECHNICAL_REPORT.md.
"""

import argparse
import sys
from pathlib import Path

from scripts.dataset.build import MIN_MOVIE_VOTES, MIN_SERIES_VOTES, build
from scripts.dataset.sources import DatasetError, fetch


def main() -> int:
    parser = argparse.ArgumentParser(description="Make the real dataset from IMDb and MovieLens")
    parser.add_argument("step", nargs="?", choices=("all", "download", "build"), default="all")
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--output", type=Path, default=Path("data/real"))
    parser.add_argument("--min-movie-votes", type=int, default=MIN_MOVIE_VOTES)
    parser.add_argument("--min-series-votes", type=int, default=MIN_SERIES_VOTES)
    parser.add_argument("--refresh", action="store_true", help="download newer files")
    args = parser.parse_args()
    try:
        if args.step != "build":
            fetch(args.raw, refresh=args.refresh)
        if args.step == "download":
            return 0
        summary = build(args.raw, args.output, args.min_movie_votes, args.min_series_votes)
    except DatasetError as exc:
        print(f"Stopped: {exc}", file=sys.stderr)
        return 1

    matching, catalogue = summary["movielens"], summary["catalogue"]
    print(f"\nMovieLens: {matching['matched_movies']:,} of {matching['movies']:,} movies are in "
          f"IMDb ({matching['match_rate']:.1%})")  # fmt: skip
    for reason, count in matching["excluded_movies"].items():
        print(f"  left out: {count:,} {reason}")
    print("Cleaning:")
    for name, count in summary["cleaning"].items():
        print(f"  {count:,} {name}")
    print("Result:")
    for name, count in catalogue.items():
        print(f"  {name.replace('_', ' ')}: {count:,}")
    print(f"\nSaved in {args.output}. Next: python -m scripts.import_csv --dir {args.output} "
          "--replace-external-ratings")  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
