# CSV format

This is the contract between the data work (Member 3) and the database import. `data/sample/` holds a small working example of every file, and `scripts/prepare_dataset.py` makes the real ones, see [DATASET_TECHNICAL_REPORT.md](DATASET_TECHNICAL_REPORT.md).

## General rules

- Encoding UTF-8, comma as separator, column names in the first row. Text that contains a comma or a quote is quoted in the standard way, as pandas `to_csv` and Python `csv` do.
- Column order does not matter. Extra columns are ignored. All columns listed below must be present, even when they are empty.
- An unknown value is an empty cell. Do not write `\N`, `NaN` or `NULL`.
- With pandas: `df.to_csv("titles.csv", index=False)`. Numbers written as `1999.0` are accepted.
- `titles.csv` is required. The other files are optional.

## titles.csv

One row for each movie or series. Key: `imdb_id`.

| Column | Type | Required | Rules |
|---|---|---|---|
| `imdb_id` | text | yes | `tt` and 7 to 10 digits, for example `tt0133093` |
| `title_type` | text | yes | `movie` or `series` |
| `name` | text | yes | up to 500 characters |
| `original_name` | text | no | up to 500 characters |
| `start_year` | integer | no | 1870 to 2100 |
| `end_year` | integer | no | not before `start_year`; empty for movies |
| `runtime_minutes` | integer | no | greater than 0 |
| `genres` | text | no | names separated by `\|`, for example `Action\|Sci-Fi` |
| `external_rating` | decimal | no | IMDb average, 1 to 10 |
| `external_votes` | integer | no | IMDb number of votes; empty means 0 |
| `movielens_id` | integer | no | `movieId` from MovieLens, used only once |
| `tmdb_id` | integer | no | |
| `overview` | text | no | up to 5000 characters |
| `poster_url` | text | no | starts with `http://` or `https://` |

Mapping from IMDb `titleType`: `movie` and `tvMovie` become `movie`; `tvSeries` and `tvMiniSeries` become `series`; the rest is left out, except when MovieLens users rated it as a movie.

## persons.csv

Key: `imdb_id`.

| Column | Type | Required | Rules |
|---|---|---|---|
| `imdb_id` | text | yes | `nm` and 7 to 10 digits |
| `name` | text | yes | up to 200 characters |
| `birth_year` | integer | no | |

## title_persons.csv

Key: `title_imdb_id`, `person_imdb_id` and `role` together.

| Column | Type | Required | Rules |
|---|---|---|---|
| `title_imdb_id` | text | yes | exists in `titles.csv` |
| `person_imdb_id` | text | yes | exists in `persons.csv` |
| `role` | text | yes | `actor`, `director` or `writer` |
| `character_name` | text | no | up to 500 characters |
| `billing_order` | integer | no | 1 is shown first |

IMDb uses both `actor` and `actress`; write `actor` for both.

## external_ratings.csv

Ratings from MovieLens users. Key: `source`, `external_user_id` and `title_imdb_id` together.

| Column | Type | Required | Rules |
|---|---|---|---|
| `source` | text | yes | `movielens` |
| `external_user_id` | integer | yes | `userId` from MovieLens |
| `title_imdb_id` | text | yes | exists in `titles.csv` |
| `score` | integer | yes | 1 to 10, which is the MovieLens rating × 2 |
| `rated_at` | date and time | no | with a time zone, for example `2020-05-01T12:00:00Z` |

`links.csv` from MovieLens connects `movieId` with the IMDb number. Add `tt` and pad the number to 7 digits: `114709` becomes `tt0114709`.

## What the import does

```
docker compose exec api python -m scripts.import_csv --dir data/real
```

- Every row is checked first. If a value is wrong, the file, line and column are printed and **nothing** is saved.
- An existing key is updated, a new key is inserted, so repeating the import creates no duplicates.
- Genres and cast of the titles in the files are replaced by what the files say.
- With `--replace-external-ratings`, all stored ratings from the sources in `external_ratings.csv` are deleted first, for example the random ones of the sample. Ratings of the users of the app are never touched.
- A `movielens_id` that is stored at another title moves to the title in the file.
- An empty `overview`, `poster_url`, `movielens_id` or `tmdb_id` does not erase a value that is already stored.
- Titles missing from a new file stay in the database, because users may have rated them.
- Rows of `title_persons.csv` and `external_ratings.csv` that point to an unknown title or person are skipped and counted.
- Popularity is recalculated for all titles at the end.
