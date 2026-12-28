# Movie Recommender Backend

REST API for a movie and series recommendation application. It provides accounts, a catalogue with search, ratings, a watchlist, favourites and recommendations.

FastAPI · PostgreSQL 18 · SQLAlchemy 2 · Alembic · Docker Compose

## Quick start

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/), running. Python and PostgreSQL are not needed on your computer.

Check the installation in PowerShell:

```powershell
docker --version
docker compose version
docker info --format "{{.ServerVersion}}"   # an error here means Docker Desktop is not running
git --version
```

Start for the first time, from the project folder:

```powershell
Copy-Item .env.example .env; docker compose up --build
```

On macOS or Linux: `cp .env.example .env && docker compose up --build`

Every next time: `docker compose up`

The first start creates the tables and loads the sample data. Then open:

- <http://localhost:8000/docs> for Swagger, where every endpoint can be tried
- <http://localhost:8000/health> to check that the API and the database work

| Task | Command |
|---|---|
| Stop | `docker compose down` |
| Stop and delete all data | `docker compose down -v` |
| Read the API log | `docker compose logs -f api` |
| Run the tests | `docker compose exec api pytest` |
| Open the database | `docker compose exec db psql -U movies` |

Code changes in `app/` reload the API automatically. After a change of `requirements.txt`, run `docker compose up --build`.

## For the frontend (Member 1)

- Base address: `http://localhost:8000`. CORS allows `http://localhost:5173` and `http://localhost:3000`; add others in `CORS_ORIGINS` in `.env`.
- [docs/mock/](docs/mock/) has a real JSON example of each response.
- Login expects **form data**, with the email in the `username` field. All other endpoints use JSON.

```js
const api = axios.create({ baseURL: "http://localhost:8000" });

const form = new URLSearchParams({ username: email, password });
const { data } = await api.post("/auth/login", form);
api.defaults.headers.common.Authorization = `Bearer ${data.access_token}`;

// Repeat "genre" for several genres: ?genre=Drama&genre=Crime
await api.get("/titles", {
  params: { genre: ["Drama", "Crime"], min_rating: 8, page: 1 },
  paramsSerializer: { indexes: null },
});
```

- Lists return `items`, `total`, `page`, `page_size` and `pages`.
- Every error has a readable `detail`. Status 422 also has `errors`, a list of `field` and `message`.

## For data science (Member 3)

**Real data.** 15,065 movies and series from IMDb and 100,759 ratings from MovieLens. The first command downloads 1.44 GB, the second one keeps all accounts and what they saved:

```powershell
docker compose exec api python -m scripts.prepare_dataset
docker compose exec api python -m scripts.import_csv --dir data/real --replace-external-ratings
docker compose exec api python -m scripts.report_dataset
```

Make a backup before the import. [docs/DATASET_TECHNICAL_REPORT.md](docs/DATASET_TECHNICAL_REPORT.md#importing-it-safely) has the commands, the sources, all decisions and what the licences allow. Git ignores `data/raw/` and `data/real/`, because the datasets must not be passed on. The last command writes a quality report with charts to `data/dataset_report/`.

> Information courtesy of IMDb (https://www.imdb.com). Used with permission. For personal and non-commercial use only: this data must not be used for a public website.

Any other files in the format of [docs/csv_format.md](docs/csv_format.md) can be imported in the same way.

**Content-based filtering** is ready and switched on in `.env.example`. It compares genres, descriptions, people, type and year with TF-IDF and cosine similarity. It notices changes of the catalogue by itself. [docs/CONTENT_BASED_TECHNICAL_REPORT.md](docs/CONTENT_BASED_TECHNICAL_REPORT.md) explains the algorithm. In a `.env` from before, set `RECOMMENDER=app.recommenders.content_based:ContentBasedRecommender` and run `docker compose up --build`.

**Evaluation.** This compares the algorithms on the MovieLens ratings and writes tables, charts and the split to `data/evaluation/`:

```powershell
docker compose exec api python -m scripts.evaluate_recommenders
```

[docs/RECOMMENDATION_EVALUATION_REPORT.md](docs/RECOMMENDATION_EVALUATION_REPORT.md) has the results, what they mean, and [how to add collaborative filtering](docs/RECOMMENDATION_EVALUATION_REPORT.md#adding-collaborative-filtering). In short: popularity finds more hidden favourites, and content-based filtering shows 30 times more of the catalogue and is better at telling the taste of a person.

`scripts.benchmark_content_based` measures speed and memory with up to 50,000 invented titles. It needs no data.

**More algorithms.** Write a class with two methods, as defined in [app/recommenders/base.py](app/recommenders/base.py). [example.py](app/recommenders/example.py) is a small working one.

```python
class HybridRecommender:
    def __init__(self) -> None: ...  # load data, train once at startup
    def recommend_for_user(self, profile, limit) -> list[Recommendation]: ...
    def similar_titles(self, imdb_id, limit) -> list[Recommendation]: ...
```

1. Save it as `app/recommenders/hybrid.py`.
2. Add its libraries, such as pandas or scikit-learn, to `requirements.txt`.
3. Set `RECOMMENDER=app.recommenders.hybrid:HybridRecommender` in `.env`.
4. Run `docker compose up --build` and check `/health`, which shows the active algorithm.

`load_training_ratings()` in `app/recommenders/training_data.py` returns MovieLens ratings together with the ratings of our users. Use it for the app and not for the evaluation, because it includes the hidden ratings.

The API removes titles the user already rated or marked as favourite. If the algorithm fails or returns too little, popular titles fill the answer.

## Endpoints

🔒 needs a login · 👑 needs an administrator

| Endpoint | Purpose |
|---|---|
| `POST /auth/register`, `POST /auth/login` | Account and access token |
| 🔒 `GET`, `PUT /users/me` | Profile |
| 🔒 `GET`, `PUT /users/me/preferences` | Favourite genres |
| `GET /titles` | Catalogue with filters, sorting and paging |
| `GET /titles/search?q=` | Search by name, with the same filters |
| `GET /titles/{id}` | Details with cast |
| 👑 `POST /titles`, `PUT`, `DELETE /titles/{id}` | Manage the catalogue |
| `GET /genres` | All genres |
| 🔒 `GET`, `POST /ratings` | Own ratings |
| 🔒 `GET`, `PUT`, `DELETE /ratings/{title_id}` | One own rating |
| 🔒 `GET`, `POST /watchlist`, `DELETE /watchlist/{title_id}` | Watchlist |
| 🔒 `GET`, `POST /favorites`, `DELETE /favorites/{title_id}` | Favourites |
| 🔒 `GET /recommendations` | Personal recommendations |
| `GET /recommendations/popular` | Popularity-based list |
| `GET /recommendations/similar/{id}` | Similar titles |
| `GET /health` | State of the API |

Filters: `title_type`, `genre`, `year_from`, `year_to`, `min_rating`, `max_rating`. Sorting: `sort_by` (`popularity`, `rating`, `votes`, `year`, `name`) and `order` (`asc`, `desc`).

### Administrator

```powershell
docker compose exec api python -m scripts.create_admin --email admin@example.com --username admin
```

The command asks for a password. It can also promote an existing account.

### Postman

Import `postman/movie-recommender.postman_collection.json` and run the folders from top to bottom. The Admin folder needs `adminEmail` and `adminPassword` in the collection variables.

## Project structure

| Folder | Content |
|---|---|
| `app/routers` | HTTP endpoints, no logic |
| `app/services` | Application logic and database queries |
| `app/schemas` | Shape and validation of requests and responses |
| `app/models` | Database tables |
| `app/core` | Settings, database, security, errors |
| `app/recommenders` | Interface for the recommendation algorithms |
| `alembic/versions` | Database migrations |
| `scripts` | Dataset, CSV import, administrator creation, evaluation and benchmark |
| `tests` | Automatic tests |

### Popularity

```
WR = v / (v + m) * R + m / (v + m) * C
```

`R` is the average rating of the title, `v` its number of votes, `C` the average of the catalogue and `m` the 75th percentile of the vote counts. IMDb votes and ratings from the application are counted together.

### Changing the database

Edit a model, then create and apply a migration:

```powershell
docker compose exec -u root api alembic revision --autogenerate -m "describe the change"
docker compose exec api alembic upgrade head
```

Read the generated file before applying it.

## Security

- Passwords are hashed with Argon2 and never returned.
- Secrets are only in `.env`, which Git ignores. `.env.example` has public example values for local work.
- Before showing the API to anyone outside your computer, set new values for `POSTGRES_PASSWORD` and `JWT_SECRET_KEY`, and `ENVIRONMENT=production`. In production the API refuses to start with the example key.

PostgreSQL stores the password when the database is first created. After changing `POSTGRES_PASSWORD`, run `docker compose down -v`, which deletes the local data, or change the password inside PostgreSQL too.

## Troubleshooting

| Message | Solution |
|---|---|
| `Copy .env.example to .env first` | The `.env` file is missing, run the first start command |
| `cannot connect to the Docker daemon`, `dockerDesktopLinuxEngine` | Start Docker Desktop and wait until it is ready |
| `port is already allocated` | Change `API_PORT` or `DB_PORT` in `.env` |
| `password authentication failed` | See the note about `POSTGRES_PASSWORD` above |
| `Import failed` | The message names the file, line and column to correct |
