# Content-based recommendations: technical report

CineMatch recommends titles whose **metadata resembles** what a user likes. It compares genres, descriptions, actors, directors, writers, names, types and years. It does not use the opinions of other users; that is collaborative filtering, which another part of the team adds.

Two other reports belong to this one: [where the data comes from](DATASET_TECHNICAL_REPORT.md) and [how good the recommendations are](RECOMMENDATION_EVALUATION_REPORT.md).

- [Architecture](#architecture)
- [Data](#data)
- [From metadata to numbers](#from-metadata-to-numbers)
- [Similar titles](#similar-titles)
- [Personal recommendations](#personal-recommendations)
- [Cold start](#cold-start)
- [Is the mathematics right?](#is-the-mathematics-right)
- [Speed and memory](#speed-and-memory)
- [Evaluation of the quality](#evaluation-of-the-quality)
- [Tests](#tests)
- [Dataset contract](#dataset-contract)
- [Security](#security)
- [Limitations](#limitations)
- [Running it](#running-it)
- [Questions to expect](#questions-to-expect)

## Architecture

```
          at the start, and in the background when the catalogue changes
PostgreSQL ── load_catalogue() ──> table of titles ── FeatureSpace ──> ContentModel
                                                                            │
----------------------------------------------------------------------------│-------------
          every request                                                     ▼
React ──> GET /recommendations/similar/{id} ─┐
      ──> GET /recommendations ──────────────┴─> services/recommendations.py ──> ContentBasedRecommender
                                                        │ too few results
                                                        └─> popular titles, or shared genres
```

| File | Content |
|---|---|
| `app/recommenders/catalogue.py` | Reads titles, genres and people into one pandas table, and calculates its version |
| `app/recommenders/content_features.py` | Preprocessing, TF-IDF, weights, similarity |
| `app/recommenders/content_based.py` | `ContentModel`: ranking, user vector, reasons. `ContentBasedRecommender`: loading and refreshing |
| `app/recommenders/evaluation.py` | Split, measures, popularity lists to compare with |
| `scripts/evaluate_recommenders.py` | Quality with real ratings: tables and charts |
| `scripts/tune_content_weights.py` | Which weights work best, without using the test part |
| `scripts/benchmark_content_based.py` | Speed and memory with invented titles: table and chart |

`ContentBasedRecommender` follows the contract in `app/recommenders/base.py`. The existing registry creates it **once**, from the `RECOMMENDER` setting. Endpoints, schemas, database tables and the frontend did not change.

### Keeping the model up to date

Vectorizing the catalogue takes seconds, so it cannot happen in every request. But a model that is never renewed does not know new titles. The solution has three parts:

1. **The model never changes.** `ContentModel` is only read after it is built, so any number of requests can use it at the same time without locks.
2. **A version of the catalogue.** PostgreSQL calculates a hash of all metadata, in about 0.3 seconds for 50,000 titles. It notices changes from the API and from the import, which runs in another process. Votes are left out, otherwise every rating would cause a new model.
3. **A replacement in one step.** At most once a minute, a request starts a check in the background. If the version is different, a new model is built and replaces the old one. No request waits, and each request uses one model from beginning to end. If the refresh fails, the old model stays.

| Change | Visible in recommendations |
|---|---|
| Rating, favourite or chosen genres | At once: the user is read from the database in every request |
| Deleted title | At once: the API shows only titles that exist |
| New or changed title | With the first check after the change, usually within a minute or two. Until then the API compares genres for a new title |
| Popularity, which decides between equal scores | When the metadata changes or the API restarts |

## Data

Everything comes from the database: 15,065 titles from IMDb, with 89,618 people. [Dataset contract](#dataset-contract) says what the algorithm needs.

| Column | Needed | Without it |
|---|---|---|
| `genres` | strongly recommended | new users get popular titles of all genres, weaker results |
| `overview` | recommended | the 0.20 for the description is always 0. This is so in the real dataset, except for the 30 sample titles |
| `title_persons.csv` | recommended | the 0.60 for people is always 0, and most of the quality is lost |
| `name`, `title_type`, `start_year` | `name` and `title_type` are required by the import | `start_year` counts as 0 |
| `external_ratings.csv` | only for the evaluation | the evaluation is not possible |

Keywords and MovieLens tags are not used, because the database has no place for them.

## From metadata to numbers

### Preprocessing

1. **Text** (`overview`, `name`): lower case, accents removed (`Détective` becomes `detective`), punctuation removed, split into words. English stop words such as *the* and *is* are dropped, because they say nothing about a film.
   `A hacker learns that his world is a simulation and joins the fight against its makers.` becomes `hacker, learns, world, simulation, joins, fight, makers`.
2. **Lists** (genres, actors, directors, writers): every entry stays whole. *Christopher Nolan* is one feature, not two words. People are identified by their IMDb id, so two people with the same name are not mixed up. Only the first 10 actors count, because in a long list every shared actor would count less.
3. **Type**: one-hot encoding, one column for `movie` and one for `series`.
4. **Year**: shared between the two nearest decades. 1997 becomes 0.3 × 1990 and 0.7 × 2000. With one column per decade, 1999 and 2000 would have nothing in common.
5. **Missing values** become a block of zeros. A missing value is not similar to anything, not even to another missing value.

### TF-IDF

A word that appears in one description says more than a word that appears in half of them. TF-IDF multiplies how often a term is in this title by how rare it is in the catalogue:

```
tfidf(t, d) = tf(t, d) * idf(t)          idf(t) = ln((1 + n) / (1 + df(t))) + 1
```

`tf` is the number of times term `t` is in title `d`, `n` the number of titles, and `df` the number of titles that contain `t`. This is the smoothed formula of scikit-learn.

The same formula is used for genres and people. In the real catalogue 8,328 of 15,065 titles are dramas, so *Drama* has an IDF of 1.59, while *Western*, with 125 titles, has 5.78. Sharing *Western* means more.

### Cosine similarity

Two titles are similar when their vectors point in the same direction:

```
                    x · y              sum of x_i * y_i
cos(x, y) = ─────────────── = ─────────────────────────────────
               |x| * |y|       sqrt(sum x_i²) * sqrt(sum y_i²)
```

There are no negative values here, so the result is between 0 (nothing in common) and 1 (same direction). The length does not matter, so a long description has no advantage over a short one. All vectors are divided by their length in advance; the cosine is then simply the dot product.

### Feature weights

Each kind of metadata is a block `b` with its own cosine. The similarity is their weighted sum:

```
similarity(x, y) = sum over b of  w_b * cos(x_b, y_b)
```

| Block | Weight | Why |
|---|---:|---|
| Actors | 0.30 | The best single feature on real ratings |
| Description | 0.20 | The only information about the story. Could not be tested, because the dataset has no descriptions |
| Directors | 0.15 | A strong sign of style |
| Writers | 0.15 | Like directors. Important for series, which have many directors |
| Genres | 0.05 | Needed, but thousands of titles have the same ones |
| Name | 0.05 | Finds sequels |
| Type | 0.05 | Slightly prefers series for series, without excluding films |
| Year | 0.05 | Slightly prefers the same period |

Type and year only **refine** a match. Titles that share nothing else get 0, because being two films from 1999 is not a resemblance.

They add up to 1. The first version was a guess, with 0.35 for genres. Real ratings showed that this was wrong: on data kept only for this purpose, the new weights raised NDCG@10 from 0.022 to 0.039. [The evaluation report](RECOMMENDATION_EVALUATION_REPORT.md#choosing-the-weights) explains how they were chosen without touching the test data. To try others:

```powershell
docker compose exec api python -m scripts.tune_content_weights --grid
```

The program only measures. Whoever wants other weights edits `CONTENT_WEIGHTS` in `content_features.py`.

In the code each block is multiplied by `sqrt(w_b)` and all blocks are put side by side. The dot product of two rows is then exactly the formula above, because `sqrt(w) * sqrt(w) = w`. One multiplication of a matrix and a vector gives the similarity with the whole catalogue.

### Why sparse

The matrix has a column for every word and person, but a title uses only a few dozen of them. Only values other than 0 are stored. A table with all similarities is never built, because it needs `n * n` numbers: 10,000 MB for 50,000 titles, instead of 34 MB. See [Speed and memory](#speed-and-memory).

## Similar titles

`GET /recommendations/similar/{id}` multiplies the matrix by the row of the selected title, removes the title itself and returns the highest scores. Every title is one row, so nothing can appear twice. When two scores are equal, the more popular title comes first.

Example from the real data, *The Matrix* and *The Matrix Reloaded*:

| Block | Weight × cosine | |
|---|---:|---|
| Directors | 0.15 × 1.000 = 0.150 | Lana and Lilly Wachowski made both |
| Writers | 0.15 × 1.000 = 0.150 | and wrote both |
| Actors | 0.30 × 0.275 = 0.083 | 4 of the first 10 are the same |
| Genres | 0.05 × 1.000 = 0.050 | both are exactly Action and Sci-Fi |
| Type | 0.05 × 1.000 = 0.050 | both are movies |
| Year | 0.05 × 0.914 = 0.046 | 1999 and 2003 |
| Name | 0.05 × 0.672 = 0.034 | *matrix* |
| Description | 0 | not in the dataset |
| **Similarity** | **0.562** | |

The answer includes a reason: the most telling thing the two titles share, in the order director, actor, writer, genres.

## Personal recommendations

### What the user thinks

| Information | Opinion |
|---|---|
| Rating 7 to 10 | liked, `(score - 5.5) / 4.5`, from 0.33 to 1 |
| Rating 5 or 6 | neutral, ignored |
| Rating 1 to 4 | disliked, the same formula, from -1 to -0.33 |
| Favourite | liked, 1. If the title also has a rating, the rating counts, because it is more exact |

5.5 is the middle of the scale from 1 to 10, and 4.5 the distance from there to both ends.

The watchlist is not used. It shows interest and not an opinion, and the `UserProfile` of the API does not contain it.

### The user vector

The user becomes a vector in the same space as the titles, with **Rocchio's formula** from information retrieval:

```
u = 0.5 * g  +  1.0 * average(liked)  -  0.25 * average(disliked)
```

`g` is an imaginary title that has only the chosen genres. The averages are weighted by the opinions. The parts reflect how good the evidence is:

- **1.0 for liked titles**, because they are specific.
- **0.5 for chosen genres**: a clear wish, but a rough one.
- **0.25 for disliked titles.** One bad horror film does not mean that somebody dislikes all horror. It lowers similar titles, but does not forbid them.

The score of a title is `u · x`. Because the dot product can be split, it is the same as this readable form:

```
score(x) =  0.5  * similarity to the chosen genres
          + 1.0  * average similarity to the titles the user liked
          - 0.25 * average similarity to the titles the user disliked
```

Example from the real data: a user chose *Crime*, rated *The Godfather* 10 (opinion 1), *The Matrix* 7 (opinion ⅓) and *Friends* 2 (disliked). The best title is *The Godfather Part II*, with a score of

```
0.5 * 0.043  +  (1 * 0.554 + 1/3 * 0.050) / (1 + 1/3)  -  0.25 * 0.000  =  0.449
```

Titles the user has rated, with any score, or marked as favourite are not recommended again. The reason names the part that added more: *Because you liked The Godfather* or *Matches your genres: Crime*. Type and year do not count here, because "both are movies" would be a strange reason.

## Cold start

| The user has | What happens |
|---|---|
| Ratings or favourites | Full formula |
| Only chosen genres, and nothing liked yet | The algorithm returns an empty list, and the API shows popular titles of these genres |
| Nothing, or only low and neutral ratings | The same, with popular titles of all genres |
| Too few matching titles | The API fills the free places with popular titles, first from the chosen genres |

The last three rows are the existing fallback in `app/services/recommendations.py`. The popularity algorithm is not repeated here.

The first version compared the chosen genres with TF-IDF. With 30 titles this looked fine. With 15,065, thousands of titles got exactly the same score, and [the evaluation](RECOMMENDATION_EVALUATION_REPORT.md#new-users) showed that popular titles of the same genres are about five times better.

A **new title** has no cold start problem: its metadata is enough to recommend it, even without a single rating. This is the main advantage over collaborative filtering.

## Is the mathematics right?

`tests/test_content_math.py` answers this with a **second implementation**. It is written from the formulas in this report with plain Python and without NumPy or scikit-learn, so it cannot repeat a mistake of the fast version. Both have to agree up to 0.000001:

- for all 870 ordered pairs of the 30 sample titles,
- for every title and four users: a rating with genres, one rating, mixed ratings, and everything together.

One test is small enough for a sheet of paper:

| Title | Genres | Year | Type |
|---|---|---|---|
| a | Crime, Drama | 1995 | movie |
| b | Drama | 1990 | movie |
| c | Drama | | series |
| d | Comedy | | movie |

```
idf(Drama) = ln((1 + 4) / (1 + 3)) + 1 = 1.22314        idf(Crime) = ln((1 + 4) / (1 + 1)) + 1 = 1.91629

genres:  cos(a, b) = 1.22314 / sqrt(1.91629² + 1.22314²)            = 0.53804
year:    1995 = (0.5, 0.5), 1990 = (1, 0):  0.5 / sqrt(0.5² + 0.5²) = 0.70711
type:    both are movies                                            = 1

similarity(a, b) = 0.05 * 0.53804 + 0.05 * 0.70711 + 0.05 * 1       = 0.11226
```

The measures of the evaluation are compared with `sklearn.metrics` on 200 random lists, each for K = 5 and K = 10.

## Speed and memory

With the **real catalogue** of 15,065 titles and 106,577 features, the model is built in 1.9 s, similar titles take 18 ms and personal lists 15 ms through the whole API. [More numbers](RECOMMENDATION_EVALUATION_REPORT.md#speed-with-the-real-data)

How does it grow? This was measured with **invented titles**, so it says nothing about the quality of recommendations. 50 requests of each kind, 10 results, on 2 CPU cores of an Intel Xeon with 2.1 GHz.

| Titles | Build | Similar titles, median (p95) | User with 100 ratings, median (p95) | Memory of the model | All similarities as a dense table |
|---:|---:|---:|---:|---:|---:|
| 1,000 | 0.08 s | 0.3 ms (0.5) | 1.3 ms (1.6) | 1 MB | 4 MB |
| 10,000 | 0.50 s | 0.8 ms (1.1) | 2.0 ms (2.6) | 7 MB | 400 MB |
| 25,000 | 1.05 s | 2.3 ms (2.6) | 4.1 ms (4.4) | 17 MB | 2,500 MB |
| 50,000 | 2.25 s | 6.4 ms (7.0) | 7.8 ms (10.0) | 34 MB | 10,000 MB |

Time and memory grow with the number of titles and not with its square. Repeat it on your computer:

```powershell
docker compose exec api python -m scripts.benchmark_content_based
```

The whole API, with 50,000 invented titles, 600,000 credits and 184,000 ratings in PostgreSQL:

| | |
|---|---|
| Import of the CSV files | 2 min 15 s, 930 MB of memory |
| Loading and building at the start | 6.3 s |
| `GET /recommendations/similar/{id}` | 19 ms (p95 21) |
| `GET /recommendations`, 10 ratings | 20 ms (p95 22) |
| `GET /recommendations`, 500 ratings | 67 ms (p95 74) |
| 30 clients at the same time | 62 requests per second, no errors |
| Memory of the server | 474 MB |

Three changes made this possible. For 50,000 titles, similar titles went from 11.9 to 3.2 ms in a direct comparison:

- To find the best 10, everything below the tenth score is dropped first. Sorting 50,000 numbers for 10 results was a third of the time.
- The big matrix is multiplied once per request and not twice.
- Every person is loaded once, instead of once for each credit. This saved 120 MB while loading.

## Evaluation of the quality

Measured with the ratings of 591 MovieLens users. The newest 20% of each person were hidden, and a hit is a hidden title with 4 stars or more.

| First 10 | Precision | Recall | NDCG | Coverage | Right at equal popularity |
|---|---:|---:|---:|---:|---:|
| **Content-based** | 0.0291 | 0.0279 | 0.0371 | **17.1%** | **69.1%** |
| Popularity, from the visible ratings | **0.0428** | **0.0317** | **0.0555** | 0.6% | 57.6% |
| *Random titles* | *0.0017* | | | | *50%* |

- It is **17 times better than chance**, but it finds fewer hidden favourites than a list of popular titles.
- It shows **30 times more** of the catalogue.
- Between two equally popular titles, it picks the one the user liked in **69%** of the cases.

[RECOMMENDATION_EVALUATION_REPORT.md](RECOMMENDATION_EVALUATION_REPORT.md) has the method, all results, charts, what they mean, and how to add another algorithm to the comparison.

## Tests

`docker compose exec api pytest` runs 228 tests on a real PostgreSQL database that is created only for them. The last complete run, on 28 December 2026 with Python 3.13 and PostgreSQL 16: 228 passed.

| File | Tests | Content |
|---|---:|---|
| `test_content_math.py` | 8 | Second implementation, calculation by hand, symmetry, range 0 to 1 |
| `test_content_based.py` | 56 | Ranking, limits, duplicates, missing metadata, unknown ids, empty catalogue, likes and dislikes, cold start, API, private data, refresh, parallel requests, awkward CSV files, speed |
| `test_evaluation.py` | 24 | Measures, split, leakage, popularity lists, new users, comparison with chance, command line program |
| `test_tuning.py` | 3 | The search for weights uses the real model, and never the test part |
| `test_dataset.py` | 37 | Pipeline, import, quality report |
| All others | 100 | Accounts, titles, lists, import, API |

## Dataset contract

The import in `scripts/import_csv.py` is the border between the dataset and everything else. **Whatever it accepts, the recommender can use.** [csv_format.md](csv_format.md) has all columns and rules. This section says what matters for the recommendations and the evaluation.

| Data | Column | Notes |
|---|---|---|
| IMDb id | `titles.imdb_id` | The key everywhere. `tt` and 7 to 10 digits |
| MovieLens id | `titles.movielens_id` | Optional and unique. Empty for series |
| Movies and series | `titles.title_type` | `movie` or `series` |
| Genres | `titles.genres` | `Action\|Sci-Fi`. Spelled the same everywhere: `Sci-Fi` and `Science Fiction` would be two genres |
| Year | `titles.start_year` | Empty when unknown |
| Description | `titles.overview` | In English, optional |
| Cast, directors, writers | `title_persons.csv` | `billing_order` decides which 10 actors count |
| Ratings | `external_ratings.csv` | 1 to 10, which is MovieLens × 2. `rated_at` is needed for a split by time |
| Tags | | No place in the database. They would need a new table |

| Case | What happens |
|---|---|
| Missing metadata | The block is 0. A title with only a name and a type is accepted, but rarely recommended |
| Title without ratings | Works like any other title |
| Same `imdb_id` or the same rating twice in a file | The import refuses the file and names the line. Nothing is saved |
| Credit or rating for an unknown title | Skipped and counted |
| Two people with the same name | Stay two people, because the id decides |

`scripts/prepare_dataset.py` makes these files. Things that it takes care of, and that another dataset would need too:

- `\N` from IMDb and `(no genres listed)` from MovieLens must become **empty cells**. Otherwise they are genres that thousands of titles share.
- If two MovieLens movies point to the same IMDb title, keep one of them and one rating per user.
- Keep the import at a reasonable size. It holds the files in memory, about 1 GB for one million rows.
- **Descriptions.** IMDb files have none, and the terms of TMDB restrict the use of its content with machine learning. Without descriptions the algorithm works with the other metadata.

### Replacing the sample data

```powershell
docker compose exec api python -m scripts.import_csv --dir data/real --replace-external-ratings
```

Accounts, ratings and lists of the users stay. The model notices the change by itself. [DATASET_TECHNICAL_REPORT.md](DATASET_TECHNICAL_REPORT.md#importing-it-safely) explains the steps, with a backup first.

## Security

| Check | Result |
|---|---|
| Secrets | Only in `.env`, which Git ignores. `.env.example` has public values for local work, and in production the API refuses to start with the example key |
| Personal recommendations | Need a valid token. The user comes from the token and never from the request, so nobody can ask for the list of somebody else |
| Input | Checked by Pydantic, and the database gets values only as parameters. SQL in a search is just text |
| Other websites | CORS allows only the addresses in `CORS_ORIGINS` |
| Logs | The recommender writes only the number of titles and features, and no user data |

Before anybody outside your computer can reach the API: set new values for `JWT_SECRET_KEY` and `POSTGRES_PASSWORD`, set `ENVIRONMENT=production`, use HTTPS and limit the number of login attempts, which the backend does not do.

## Limitations

- **More of the same.** Somebody who likes only crime films gets crime films. Surprises need the opinions of other users.
- **No sense of quality.** A bad film with the right genres scores like a good one. Popularity only decides between equal scores.
- **Words, not meaning.** *Spaceship* and *starship* have nothing in common for TF-IDF, and *family* and *families* are different words. Descriptions should be in English, because the stop words are.
- **One average taste.** Somebody who likes horror and cartoons gets a vector between the two.
- **Less accurate than popularity** at guessing what MovieLens users rated, see [Evaluation](#evaluation-of-the-quality).
- **Famous people pull.** With 0.60 for actors, directors and writers, somebody who liked one film gets many films of the same director. Fewer titles of one person in a list would be a useful next step.
- **Series were not evaluated**, because MovieLens has almost none.
- **Depends on metadata.** A title without genres, people and a description can only match by its name.
- **One model for each server process.** With several processes, each needs its own memory and refreshes on its own.

## Running it

In `.env`:

```
RECOMMENDER=app.recommenders.content_based:ContentBasedRecommender
```

```powershell
docker compose up --build
```

`--build` is needed once, because `requirements.txt` has new libraries. Then <http://localhost:8000/health> shows the name of the algorithm. If it says `failed to load`, the reason is in `docker compose logs api`, and the API uses popular titles in the meantime. An empty `RECOMMENDER=` switches back.

Tests:

```powershell
docker compose exec api pytest                               # all
docker compose exec api pytest tests/test_content_based.py   # one file
```

## Questions to expect

**Why cosine and not Euclidean distance?** Euclidean distance depends on length: a long and a short description of the same story would be far apart. Cosine compares only the direction.

**Why not one TF-IDF over all text together?** Then a description of 30 words would outweigh 2 genres, only because it is longer. Separate blocks make the influence of each part a visible decision.

**Why TF-IDF and not word embeddings or a neural network?** Every score can be explained and calculated by hand, there is nothing to train, and it runs in milliseconds without a graphics card. The price is that synonyms are not recognised.

**Why is a dislike not as strong as a like?** People dislike a film for many reasons, such as the acting or the length, that say little about its genre. The original Rocchio formula also gives negative examples a smaller weight.

**Why does the list not contain the best-rated films?** The algorithm answers *what is similar*, not *what is good*. Quality comes from the popularity list, and later from collaborative filtering.

**Why not store all similarities in advance?** 50,000 titles have 2.5 billion pairs, 10 GB. One multiplication with a sparse matrix takes a few milliseconds and is always up to date.

**What if two people rate at the same moment as the model is replaced?** Each request takes the model once at the beginning and keeps it. The old one is removed from memory when the last request has finished with it.

**Where is the training?** There is none in the sense of learned weights. The model learns the vocabulary and the IDF values from the catalogue, and the user vector from the profile. The eight weights were chosen by comparing combinations on real ratings.

### Sources

- C. D. Manning, P. Raghavan, H. Schütze: *Introduction to Information Retrieval*, 2008. Chapter 6: TF-IDF and cosine similarity. Chapter 8: evaluation. Chapter 9: Rocchio's formula.
- M. J. Pazzani, D. Billsus: *Content-Based Recommendation Systems*, in *The Adaptive Web*, 2007.
- F. M. Harper, J. A. Konstan: *The MovieLens Datasets: History and Context*, ACM TiiS 5(4), article 19, 2015. <https://doi.org/10.1145/2827872>
- Information courtesy of IMDb (<https://www.imdb.com>). Used with permission.
