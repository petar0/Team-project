"""Step 2, transform: read the IMDb files and clean their values.

The files have up to 100 million lines, but we need only some thousand titles. So every
file is read line by line, and only lines whose id is wanted are kept. The memory needed
depends on the result and not on the size of the file.
"""

import gzip
import json
from collections import Counter
from collections.abc import Collection
from pathlib import Path

import pandas as pd

from scripts.dataset.sources import DatasetError

MISSING = "\\N"  # how IMDb writes an unknown value

# One day. Longer values are art projects or the length of a whole series.
MAX_RUNTIME = 24 * 60
YEARS = range(1870, 2101)  # the same limits as in docs/csv_format.md
MAX_NAME = 500


def read_rows(path: Path, columns: list[str], keep: Collection[str] | None = None) -> pd.DataFrame:
    """Lines of an IMDb file whose first column is in `keep`, or all lines without it.

    An unknown value becomes None. Everything else stays text: a film can be called
    "None", "NA" or "1917", and pandas would turn all three into something else.
    """
    wanted = None if keep is None else {value.encode() for value in keep}
    rows, broken = [], 0
    try:
        with gzip.open(path) as file:
            header = file.readline().decode("utf-8").rstrip("\r\n").split("\t")
            positions = [header.index(name) for name in columns]
            for line in file:
                if wanted is not None and line.partition(b"\t")[0] not in wanted:
                    continue
                values = line.decode("utf-8").rstrip("\r\n").split("\t")
                if len(values) != len(header):
                    broken += 1
                    continue
                rows.append([None if values[p] == MISSING else values[p] for p in positions])
    except FileNotFoundError as exc:
        raise DatasetError(f"{path} does not exist, download the files first") from exc
    except ValueError as exc:
        raise DatasetError(f"{path.name} has no column {exc}") from exc
    except (OSError, EOFError) as exc:
        raise DatasetError(f"{path.name} is incomplete or damaged ({exc})") from exc
    table = pd.DataFrame(rows, columns=columns, dtype=object)
    table.attrs["broken_lines"] = broken
    return table


def whole_numbers(
    values: pd.Series, allowed: range, problems: Counter | None = None, name: str = ""
) -> pd.Series:
    """Numbers inside the allowed range. Others become empty and are counted."""
    numbers = pd.to_numeric(values, errors="coerce")
    valid = numbers.between(allowed.start, allowed.stop - 1) & (numbers % 1 == 0)
    if problems is not None:
        problems[name] += int((values.notna() & ~valid).sum())
    return numbers.where(valid).astype("Int64")


def read_votes(path: Path) -> pd.DataFrame:
    """Average rating and number of votes, indexed by title. These are averages over all
    IMDb users and never the opinion of one person."""
    table = read_rows(path, ["tconst", "averageRating", "numVotes"])
    table["averageRating"] = pd.to_numeric(table["averageRating"], errors="coerce")
    table["numVotes"] = pd.to_numeric(table["numVotes"], errors="coerce")
    valid = table["averageRating"].between(1, 10) & (table["numVotes"] >= 0)
    table = table[valid].drop_duplicates("tconst")
    return table.astype({"numVotes": "int64"}).set_index("tconst")


def clean_titles(basics: pd.DataFrame, problems: Counter) -> pd.DataFrame:
    """Check names, years and runtimes. Wrong values become empty, the title stays."""
    titles = basics.drop_duplicates("tconst").copy()
    problems["repeated title lines"] += len(basics) - len(titles)
    name = titles["primaryTitle"].fillna(titles["originalTitle"]).str.strip().str[:MAX_NAME]
    titles["name"] = name.where(name != "")
    titles["original_name"] = titles["originalTitle"].str.strip().str[:MAX_NAME]
    titles["start_year"] = whole_numbers(titles["startYear"], YEARS, problems, "invalid years")
    titles["end_year"] = whole_numbers(titles["endYear"], YEARS, problems, "invalid years")
    impossible = (titles["end_year"] < titles["start_year"]).fillna(False)
    problems["end before start"] += int(impossible.sum())
    titles["end_year"] = titles["end_year"].mask(impossible)
    titles["runtime_minutes"] = whole_numbers(
        titles["runtimeMinutes"], range(1, MAX_RUNTIME + 1), problems, "invalid runtimes"
    )
    return titles


def read_characters(value: str | None) -> str | None:
    """'["Neo","Thomas Anderson"]' becomes 'Neo / Thomas Anderson'."""
    if not value:
        return None
    try:
        names = json.loads(value)
    except json.JSONDecodeError:
        return None
    return " / ".join(str(name).strip() for name in names)[:MAX_NAME].strip() or None
