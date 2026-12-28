# The dataset: technical report

CineMatch uses two official datasets. **IMDb** says what a title is: name, year, genres, cast, average rating. **MovieLens** says who liked what: 610 anonymous people and their ratings. This report explains how the two become one catalogue of 15,065 titles, which decisions were made and why, and how to repeat everything.

- [Sources and licences](#sources-and-licences)
- [The pipeline](#the-pipeline)
- [Which titles are in the catalogue](#which-titles-are-in-the-catalogue)
- [Cleaning and merging](#cleaning-and-merging)
- [The result](#the-result)
- [Importing it safely](#importing-it-safely)
- [Data quality](#data-quality)
- [The data for collaborative filtering](#the-data-for-collaborative-filtering)
- [Tests](#tests)
- [Limitations](#limitations)
- [Questions to expect](#questions-to-expect)

## Sources and licences

| File | Size | What it is used for |
|---|---:|---|
| `ml-latest-small.zip` (MovieLens) | 1.0 MB | 100,836 ratings of 610 people, 9,742 movies, and `links.csv` with their IMDb ids |
| `title.basics.tsv.gz` (IMDb) | 233.0 MB | Type, names, years, runtime, genres |
| `title.ratings.tsv.gz` | 8.8 MB | Average rating and number of votes |
| `title.crew.tsv.gz` | 84.8 MB | Directors and writers |
| `title.principals.tsv.gz` | 796.8 MB | Actors, their characters and order |
| `name.basics.tsv.gz` | 315.2 MB | Names and birth years |

All six were downloaded on 28 December 2026 from <https://datasets.imdbws.com/> and <https://files.grouplens.org/datasets/movielens/>, 1.44 GB together. IMDb replaces its files **every day** and does not keep old ones, so the exact version is fixed by the SHA-256 checksums. `data/raw/manifest.json` has them for the downloads, and `data/real/summary.json` for the files the result was made from.

### What the licences allow

| | IMDb | MovieLens |
|---|---|---|
| Use | Personal and non-commercial | Research. Commercial use needs permission |
| Passing on the files | No | Only under the same conditions |
| Must be mentioned | *Information courtesy of IMDb (https://www.imdb.com). Used with permission.* The app shows this sentence at the bottom of every page | Harper and Konstan, 2015, see [Sources](#sources) |
| Pages | [Datasets](https://data.imdb.com/non-commercial-datasets/), [terms](https://help.imdb.com/article/imdb/general-information/can-i-use-imdb-data-in-my-software/G5JTRESSHJBBHTGX) | `README.txt` in the zip, [overview](https://grouplens.org/datasets/movielens/) |

What follows from this:

- **The data is not on GitHub.** Git ignores `data/raw/`, `data/real/` and `data/backup/`. Every member creates the files with the pipeline.
- **A demonstration on your own computer fits these terms. A public website does not**, because IMDb does not allow its data to be used for an online movie database. Ask IMDb before putting the app on the internet.
- **No descriptions and no posters.** The two datasets have none, and nothing was invented or collected from web pages. TMDB has both, but its terms restrict the use of its content with machine learning, so it is not used.

This is a summary for the project and not legal advice.

### Is a larger MovieLens better?

| | `ml-latest-small`, used now | `ml-32m` |
|---|---|---|
| Ratings, people | 100,836 and 610 | 32 million and 200,948 |
| Download | 1 MB | 239 MB |
| Purpose, according to its authors | Teaching and development. It can change, so it is not meant for research results that are shared | Stable benchmark for research |

More people would make the differences between algorithms clearer and would help collaborative filtering most, because 3,431 of the 9,701 rated titles have only one rating now. The price: this pipeline and the import hold the ratings in memory, and 32 million of them would need tens of gigabytes. The realistic way is a random sample of about 5,000 to 10,000 people. The pipeline does not support it yet, and nothing was downloaded. For a course project the small version is a good choice, as long as the report says which one was used.

## The pipeline

```
     1. extract                 2. transform                        3. load
 datasets.imdbws.com ─┐
 files.grouplens.org ─┴─> data/raw ──> imdb.py ─────┐
        sources.py        6 files      movielens.py ─┴─> build.py ──> data/real ──> import_csv.py ──> PostgreSQL
                                       clean             merge        5 CSV files    check, save          │
                                                                      summary.json                        ▼
                                                                                               report_dataset.py
```

| File in `scripts/` | Task |
|---|---|
| `dataset/sources.py` | Downloads, checks and remembers the origin of every file |
| `dataset/imdb.py` | Reads and cleans the IMDb files |
| `dataset/movielens.py` | Reads and cleans MovieLens, straight from the zip file |
| `dataset/build.py` | Chooses titles, merges, writes the CSV files |
| `prepare_dataset.py` | The command line program for the steps above |
| `import_csv.py` | Existing import. New is `--replace-external-ratings` |
| `report_dataset.py` | Counts what is really in the database, and draws the charts |

Design decisions:

- **A file is downloaded once.** A complete file in `data/raw/` is used again, also if a browser put it there. `--refresh` gets new versions.
- **Damage is found before the work starts.** Gzip and zip contain checksums. Each file is read once completely, and the first line has to contain the expected columns. An incomplete download has the ending `.part`, so it can never be mistaken for a complete one, and is tried three times.
- **Large files are read line by line.** `title.principals` alone would need many gigabytes as a table. Only lines of the chosen titles are kept, so the whole step needs 660 MB of memory and 88 seconds.
- **The zip file is not unpacked.** Its three files are read by their exact names, so a manipulated archive cannot write anywhere on the disk.
- **All or nothing.** The CSV files are written under another name first and renamed at the end. An error in the middle leaves the old result untouched.
- **The same input gives the same output**, byte by byte. A test checks this.
- **IMDb writes `\N` for unknown.** It becomes an empty cell. Real values such as a film called *None* or a person called *Null* stay as they are.

### Repeating it

```powershell
docker compose up --build -d
docker compose exec api python -m scripts.prepare_dataset
```

The first time downloads 1.44 GB. `download` or `build` at the end of the command does only this step.

## Which titles are in the catalogue

| Group | Rule | Titles |
|---|---|---:|
| MovieLens movies | All that can be connected with IMDb | 9,719 |
| More movies | At least 25,000 votes on IMDb | 2,500 |
| TV series | At least 10,000 votes on IMDb | 2,846 |
| **Together** | | **15,065** |

- **Every matched MovieLens movie stays, however unknown it is.** Leaving out the unpopular ones would make the evaluation easier than reality and favour popular titles.
- **The other two groups are for the people who use the app.** MovieLens has almost no series, and its ratings end in September 2018. Without these groups there would be no *Oppenheimer* and no *Squid Game*.
- **The limits are for size.** They give a catalogue between 10,000 and 20,000 titles that people know. Series need fewer votes, because series get fewer votes on IMDb. `--min-movie-votes` and `--min-series-votes` change them.

IMDb has eleven types of titles, the app has two:

| IMDb type | Becomes |
|---|---|
| `movie`, `tvMovie` | movie |
| `tvSeries`, `tvMiniSeries` | series |
| `video`, `short`, `tvShort`, `tvSpecial`, `tvEpisode` | movie, but **only** when MovieLens users rated it as a movie: 397 titles. Otherwise left out |
| `videoGame`, `tvPilot` | left out |

87 MovieLens "movies" are series on IMDb, for example mini-series. They are series here too, because IMDb is the standard for all metadata.

## Cleaning and merging

### Connecting the two datasets

The connection is the **IMDb id** and never the name. `links.csv` says that MovieLens movie 1 is IMDb 0114709, which becomes `tt0114709`. Names are not safe: there is a *Titanic* from 1953 and one from 1997, and MovieLens writes `Matrix, The (1999)`.

| | |
|---|---:|
| MovieLens movies | 9,742 |
| Found on IMDb | 9,719 (99.76%) |
| Left out: IMDb does not have this id any more | 23 |
| Ratings | 100,836 |
| Ratings of titles in the catalogue | 100,759 (99.92%) |

IMDb sometimes deletes an entry or merges it with another one. These 23 movies were **not** matched by name, because a wrong match is worse than a missing one. Each of them is in `data/real/excluded_movielens.csv` with its name and the reason.

### Rules, and how often they were needed

| Problem | Solution | Found |
|---|---|---:|
| Movie without an IMDb id, or unknown to IMDb | Left out and listed | 23 |
| Two MovieLens entries for the same IMDb title | The one with more ratings stays and gets the ratings of the other | 0 |
| A person rated the same title twice | The newest rating counts | 0 |
| Rating outside 0.5 to 5, or no half star | Left out | 0 |
| Year outside 1870 to 2100, or end before start | Emptied | 0 |
| Runtime of 0 or of more than a day | Emptied | 1 |
| Title for adults, or IMDb-only title without genres or year | Left out | 1 |
| IMDb has no genres | MovieLens genres, with *Children* as *Family* and without *IMAX* | 0 |
| An actor with several characters has several lines | One line: *Group Capt. Lionel Mandrake / President Merkin Muffley / Dr. Strangelove* | 13,279 |
| More than 10 people in one role | The first 10 in the order of IMDb | 37,434 |
| Credit of a person without a name | Left out | 3 |

Many counts are 0, because both datasets are well kept. The rules stay, because IMDb changes every day. Tests try each of them with invented files.

**Ratings are multiplied by 2.** MovieLens has 0.5 to 5 stars in half steps and the app has whole numbers from 1 to 10. Nothing is lost: 4.5 stars become 9.

**An IMDb average is not the rating of a person.** It is stored in `external_rating` and used for the popularity list and to show it. Only MovieLens ratings go into `external_ratings`, and only these are used for the evaluation. No rating was invented.

## The result

`data/real/` has exactly the format of [csv_format.md](csv_format.md), so the import did not need a second format.

| File | Rows | Key | Content |
|---|---:|---|---|
| `titles.csv` | 15,065 | `imdb_id` | 12,132 movies and 2,933 series, with `movielens_id` when there is one |
| `persons.csv` | 89,618 | `imdb_id` | Name and birth year |
| `title_persons.csv` | 223,504 | title, person, role | Actors, directors, writers |
| `external_ratings.csv` | 100,759 | source, user, title | MovieLens ratings from 1 to 10, with the time |
| `excluded_movielens.csv` | 23 | `movielens_id` | What was left out, and why. Not imported |
| `summary.json` | | | Sources with checksums, rules and all counts of this report |

`titles.csv` is also the **mapping** between the two datasets: one row with `imdb_id`, `movielens_id` and `tmdb_id`.

## Importing it safely

**What is in danger?** The database also has accounts, ratings, favourites and watchlists of the people who use the app. The import must not touch them. It never drops or empties a table, works in one transaction, and saves nothing if a single row is wrong.

### Step by step

**1. Check that this is your local database.** `ENVIRONMENT` has to be `development` in `.env`. See what is in it:

```powershell
docker compose up --build -d
docker compose exec db psql -U movies -c "select (select count(*) from users) users, (select count(*) from ratings) ratings, (select count(*) from titles) titles, (select count(*) from external_ratings) external_ratings"
```

**2. Make a backup.** It contains the accounts, so Git ignores the folder.

```powershell
mkdir data/backup -Force
docker compose exec db pg_dump -U movies -d movies -Fc -f /tmp/before-real-data.dump
docker compose cp db:/tmp/before-real-data.dump data/backup/before-real-data.dump
```

Do not write `pg_dump ... > file` in PowerShell. Older versions change the bytes of the file and the backup is useless.

**3. Import.** The app can keep running.

```powershell
docker compose exec api python -m scripts.import_csv --dir data/real --replace-external-ratings
```

**4. Look at the result.** Run the query from step 1 again: users and ratings must be the same.

**If something is wrong**, go back to the backup. This replaces **everything** in the database with the state of step 2:

```powershell
docker compose stop api
docker compose cp data/backup/before-real-data.dump db:/tmp/before-real-data.dump
docker compose exec db pg_restore -U movies -d movies --clean --if-exists /tmp/before-real-data.dump
docker compose start api
```

### What happens to the sample data

| Sample data | With `--replace-external-ratings` |
|---|---|
| 30 titles | All 30 are also in the real dataset, so they are updated. They keep their ids, their short descriptions, and everything that people saved for them |
| 135 random ratings of invented MovieLens users | **Deleted.** They have the same user numbers as real MovieLens people and would spoil every evaluation |
| Accounts, ratings, favourites and lists of the app | Not touched |

Without the option, nothing is deleted. The option removes only ratings whose `source` is also in the new file, here `movielens`.

**Who are the MovieLens people?** Only a number, such as `movielens:42`, in the table `external_ratings`. They get no account, cannot sign in, and are never connected with a user of the app who happens to have the number 42.

### Tried before

The whole procedure was tried on a copy with sample data and three accounts that had ratings, favourites and lists, in PostgreSQL 16:

| | |
|---|---|
| Import while the API was running | 45 s |
| Accounts and everything they saved | unchanged, compared before and after |
| Second import of the same files | the same counts, no duplicates |
| Recommendations | The API noticed the new catalogue without a restart |
| Backup, changes, restore | all counts as in the backup |
| Size of the database | 84 MB |

## Data quality

These numbers were counted **in the database** after the import. Repeat it with:

```powershell
docker compose exec api python -m scripts.report_dataset
```

It writes `report.md`, `statistics.json` and two charts to `data/dataset_report/`, and warns when the database and the files do not agree.

![Titles, matching, genres and decades](images/dataset_catalogue.png)

![Ratings, users and titles](images/dataset_ratings.png)

| Missing | Titles | |
|---|---:|---|
| Genres, year, IMDb rating | 0 | |
| Runtime | 133 | 0.9% |
| Actors | 484 | 3.2%, and 390 of them are documentaries |
| Directors | 7 | |
| Writers | 235 | 1.6% |
| Description, poster | 15,065 | 100%, except the 30 descriptions of the sample when they are already in the database |

| Ratings of people | |
|---|---:|
| People | 610 |
| Ratings of one person: lowest, median, highest | 19, 70, 2,695 |
| Ratings of one title, median | 3 |
| Titles with only one rating | 3,431 of 9,701 |
| Sparsity | 98.30% |

What this means:

- **Sparsity** is the empty part of a table with all people and all rated titles. A typical title has 3 ratings, which is little to learn from. This is the main difficulty for collaborative filtering.
- **People are kind.** 48% of the ratings have 4 stars or more, because people choose films that they expect to like.
- **A few people rate a lot.** Three of them have more than 2,000 ratings. The evaluation therefore averages over people and not over ratings.
- **Drama is everywhere**: 55% of all titles. Sharing this genre says very little.

## The data for collaborative filtering

Everything has a stable key, so nothing depends on names or on numbers that change with an import.

| What | Where | Key |
|---|---|---|
| People | `external_ratings.csv` | `external_user_id`, in Python `movielens:42` |
| Titles | `titles.csv` | `imdb_id` |
| Ratings with time | `external_ratings.csv`, or `load_interactions(db)` | person and title |
| Metadata | `titles.csv`, `title_persons.csv`, or `load_catalogue(db)` | `imdb_id` |
| **The split** | `data/evaluation/split/` after an evaluation | |

The evaluation saves its split, so any program, also a notebook, can use exactly the same one:

| File | Rows | Rule |
|---|---:|---|
| `train.csv` | 80,613 | The older 80% of each person. **Learn only from this** |
| `test.csv` | 20,146 | The newest 20%. Only for the final result |
| `candidates.csv` | 9,701 | The titles that may be recommended |

```python
import pandas as pd

train = pd.read_csv("data/evaluation/split/train.csv")  # user, imdb_id, score, rated_at
matrix = train.pivot(index="user", columns="imdb_id", values="score")  # 610 people
```

How to build an algorithm, register it and compare it is explained in [RECOMMENDATION_EVALUATION_REPORT.md](RECOMMENDATION_EVALUATION_REPORT.md#adding-collaborative-filtering).

## Tests

`tests/test_dataset.py` has 37 tests. They use small invented files that contain every problem above on purpose, need no internet, and run on a real PostgreSQL database that exists only for them.

| Topic | Examples |
|---|---|
| Reading | `\N`, ids with and without zeros, impossible years, broken lines, characters that are not valid JSON |
| Merging | Movies without a link, unknown to IMDb or entered twice, games, episodes that are films, both limits |
| Ratings | Values that do not exist, repeated ratings, ratings of titles that were left out |
| Files | Missing, empty, damaged, a web page instead of data, a download that stops |
| Import | Twice the same result, accounts and lists stay, sample ratings disappear, only with the option |
| Afterwards | Recommendations work with the result, and the report counts correctly |

## Limitations

- **The ratings are old and few.** They come from 610 people between 1996 and 2018. How well newer films and series are recommended cannot be measured with them.
- **Series are not evaluated.** Only 87 of 2,933 have ratings from people.
- **IMDb ratings are from today.** The averages and votes of December 2026 contain opinions from after the MovieLens ratings. This matters only for the IMDb popularity list, see the evaluation report.
- **Popular on IMDb is not popular everywhere.** Its users are mostly from English-speaking countries, and the limits by votes follow their taste.
- **No descriptions.** The algorithm supports them, but there are only the 30 of the sample. The story of a film is therefore unknown to it.
- **Only the first 10 people for each role.** Somebody with a small part in a film is missing there.
- **Another day gives slightly different numbers**, because IMDb changes daily. Keep `data/raw/` to repeat exactly this result.

## Questions to expect

**Why not take everything from IMDb?** It has millions of titles, most of them single episodes without votes. Search results would be full of titles that nobody knows, and there would still be no ratings of single people.

**Why IMDb genres and not those of MovieLens?** The 5,346 titles outside MovieLens have only IMDb genres. With two systems, *Children* and *Family* would be different genres and similar films would not match.

**Why not repair the 23 missing movies by hand?** It is 0.2%. Changes by hand cannot be repeated with new files.

**Is it ETL or ELT?** ETL: extract, transform, load. The files are cleaned before they reach the database. Only 17 MB of 1.44 GB are left, so loading everything first would be a waste.

**How do you know that nothing went wrong in between?** The report counts in the database, independent of the program that wrote the files, and compares both. Every excluded movie is listed.

### Sources

- F. M. Harper, J. A. Konstan: *The MovieLens Datasets: History and Context*. ACM Transactions on Interactive Intelligent Systems 5(4), article 19, 2015. <https://doi.org/10.1145/2827872>
- Information courtesy of IMDb (<https://www.imdb.com>). Used with permission.
