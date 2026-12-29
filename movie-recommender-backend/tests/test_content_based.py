"""The algorithm on small catalogues with answers that can be worked out by hand,
then the same algorithm behind the real API."""

import itertools
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from pathlib import Path
from threading import Event
from time import monotonic, perf_counter, sleep

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import delete, select, update

from app.core.config import get_settings
from app.models import Genre, Person, PersonRole, Title, TitleGenre, TitlePerson
from app.recommenders import content_based
from app.recommenders.base import UserProfile
from app.recommenders.catalogue import load_catalogue
from app.recommenders.content_based import ContentBasedRecommender, ContentModel, opinion
from app.recommenders.content_features import WEIGHTS, FeatureSpace
from app.recommenders.registry import get_recommender, recommender_status
from app.services import recommendations
from scripts.benchmark_content_based import synthetic_catalogue
from scripts.import_csv import run_import

PATH = "app.recommenders.content_based:ContentBasedRecommender"


def catalogue(**titles: dict) -> pd.DataFrame:
    """Every keyword is one title, the most popular first. What is not given is missing."""
    empty = {
        "title_type": "movie",
        "name": "",
        "overview": None,
        "start_year": None,
        "vote_count": 10,
        "genres": [],
        "directors": [],
        "writers": [],
        "actors": [],
    }
    rows = [{"imdb_id": imdb_id, **empty, **values} for imdb_id, values in titles.items()]
    return pd.DataFrame(rows, columns=["imdb_id", *empty])


def ids(results) -> list[str]:
    return [item.imdb_id for item in results]


@pytest.fixture
def films() -> pd.DataFrame:
    nolan, mann, pacino = "nm1 Christopher Nolan", "nm2 Michael Mann", "nm3 Al Pacino"
    return catalogue(
        heist={"genres": ["Crime"], "directors": [mann], "actors": [pacino], "name": "Heist"},
        dream={"genres": ["Sci-Fi"], "directors": [nolan], "name": "Dream"},
        space={"genres": ["Sci-Fi"], "directors": [nolan], "name": "Space"},
        mafia={"genres": ["Crime", "Drama"], "actors": [pacino], "name": "Mafia"},
        robot={"genres": ["Sci-Fi"], "title_type": "series", "name": "Robot"},
        comic={"genres": ["Comedy"], "name": "Comic"},
        dramedy={"genres": ["Comedy", "Drama"], "name": "Dramedy"},
    )


# --- Similar titles


def test_weights_add_up_to_one():
    assert sum(WEIGHTS.values()) == pytest.approx(1)


def test_similarity_is_the_weighted_sum_of_cosines():
    # Genres: x = (a, b) and y = (a), each genre in the catalogue twice, so all IDF
    # values are equal and the cosine is 1 / sqrt(2). Both are movies.
    model = ContentModel(
        catalogue(x={"genres": ["A", "B"]}, y={"genres": ["A"]}, z={"genres": ["B"]})
    )
    expected = WEIGHTS["genres"] / np.sqrt(2) + WEIGHTS["title_type"]
    assert [item.score for item in model.similar_titles("x", 10)] == pytest.approx([expected] * 2)


def test_equal_titles_have_similarity_one():
    twin = {
        "name": "Twin",
        "overview": "A story about twins",
        "start_year": 1997,
        "genres": ["Drama"],
        "directors": ["nm1 A"],
        "writers": ["nm2 B"],
        "actors": ["nm3 C"],
    }
    result = ContentModel(catalogue(one=twin, two=twin)).similar_titles("one", 5)
    assert result[0].score == pytest.approx(1)


def test_similar_titles_ranking(films):
    results = ContentModel(films).similar_titles("dream", 10)
    # Genre and director, then the genre alone. The series is found too.
    assert ids(results) == ["space", "robot"]
    assert [item.reason for item in results] == [
        "Same director: Christopher Nolan",
        "Shares genres: Sci-Fi",
    ]


def test_results_are_limited_unique_sorted_and_without_the_title_itself():
    model = ContentModel(
        catalogue(**{f"t{n}": {"genres": ["Drama"], "start_year": 1950 + n} for n in range(50)})
    )
    for limit in (1, 10, 100):
        results = model.similar_titles("t7", limit)
        assert len(results) == min(limit, 49)
        assert len(set(ids(results))) == len(results)
        assert "t7" not in ids(results)
        scores = [item.score for item in results]
        assert scores == sorted(scores, reverse=True)


def test_repeated_row_in_the_catalogue_is_recommended_once(films):
    model = ContentModel(pd.concat([films, films]))
    assert ids(model.similar_titles("dream", 10)) == ["space", "robot"]


def test_more_popular_title_wins_a_tie():
    same = {"genres": ["Drama"]}
    model = ContentModel(catalogue(first=same, second=same, third=same))
    assert ids(model.similar_titles("third", 5)) == ["first", "second"]


def test_unknown_title_gives_nothing(films):
    assert ContentModel(films).similar_titles("missing", 10) == []


def test_empty_catalogue():
    model = ContentModel(catalogue())
    assert model.similar_titles("x", 10) == []
    assert model.recommend_for_user(UserProfile(1, {"x": 9}, frozenset("y"), {"Drama"}), 10) == []


def test_missing_metadata():
    model = ContentModel(
        catalogue(
            nothing={},
            stop_words={"overview": "it is the", "name": "The"},
            overview={"overview": "A detective"},
            other={"overview": "The DÉTECTIVE!", "genres": ["Crime"]},
        )
    )
    assert model.similar_titles("nothing", 10) == []
    assert model.similar_titles("stop_words", 10) == []
    # Case, accents and punctuation do not matter.
    result = model.similar_titles("overview", 10)
    assert (ids(result), result[0].reason) == (["other"], "Similar name or story")


def test_type_and_year_alone_are_not_a_resemblance():
    years = {"start_year": 1999}
    model = ContentModel(
        catalogue(a={"genres": ["Crime"], **years}, b={"genres": ["Music"], **years})
    )
    assert model.similar_titles("a", 10) == []


def test_close_years_are_more_similar():
    drama = {"genres": ["Drama"]}
    model = ContentModel(
        catalogue(
            old=drama | {"start_year": 1960},
            near=drama | {"start_year": 2000},
            none=drama,
            query=drama | {"start_year": 1999},
        )
    )
    assert ids(model.similar_titles("query", 10))[0] == "near"


def test_people_with_the_same_name_are_different_people():
    model = ContentModel(
        catalogue(
            a={"actors": ["nm1 John Smith"]},
            b={"actors": ["nm2 John Smith"]},
            c={"actors": ["nm1 John Smith"]},
        )
    )
    assert ids(model.similar_titles("a", 10)) == ["c"]


def test_feature_matrix_is_sparse(films):
    matrix = FeatureSpace(films).matrix
    assert matrix.format == "csr"
    assert matrix.nnz < matrix.shape[0] * matrix.shape[1] / 2


# --- Personal recommendations


def recommend(films, limit=10, **profile) -> list:
    return ContentModel(films).recommend_for_user(UserProfile(1, **profile), limit)


@pytest.mark.parametrize(("score", "value"), [(10, 1), (7, 1 / 3), (6, 0), (5, 0), (1, -1)])
def test_opinion(score, value):
    assert opinion(score) == pytest.approx(value)


def test_liked_titles_lead_to_similar_ones(films):
    results = recommend(films, ratings={"dream": 9})
    assert ids(results) == ["space", "robot"]
    assert results[0].reason == "Because you liked Dream"


def test_favorite_counts_as_liked(films):
    assert ids(recommend(films, favorites=frozenset({"dream"}))) == ["space", "robot"]


def test_known_titles_are_not_recommended_again(films):
    found = ids(recommend(films, ratings={"dream": 9, "space": 5}, favorites=frozenset({"robot"})))
    assert not {"dream", "space", "robot"} & set(found)


def test_disliked_title_lowers_similar_ones(films):
    liked = {"mafia": 10}
    before = {item.imdb_id: item.score for item in recommend(films, ratings=liked)}
    after = {item.imdb_id: item.score for item in recommend(films, ratings=liked | {"comic": 1})}
    assert after["dramedy"] < before["dramedy"]


def test_only_negative_or_neutral_ratings_recommend_nothing(films):
    assert recommend(films, ratings={"dream": 1, "comic": 3}) == []
    assert recommend(films, ratings={"dream": 5, "comic": 6}) == []


def test_rating_is_more_exact_than_favorite(films):
    assert recommend(films, ratings={"dream": 2}, favorites=frozenset({"dream"})) == []


def test_stronger_opinion_counts_more(films):
    assert ids(recommend(films, ratings={"dream": 10, "heist": 7}, limit=1)) == ["space"]
    assert ids(recommend(films, ratings={"dream": 7, "heist": 10}, limit=1)) == ["mafia"]


def test_unknown_titles_in_the_profile_are_ignored(films):
    assert ids(recommend(films, ratings={"missing": 10, "dream": 9})) == ["space", "robot"]


def test_chosen_genres_count_next_to_ratings(films):
    without = {item.imdb_id: item for item in recommend(films, ratings={"heist": 7})}
    chosen = frozenset({"comedy"})
    results = recommend(films, ratings={"heist": 7}, preferred_genres=chosen)
    with_genres = {item.imdb_id: item for item in results}
    assert "comic" not in without
    assert with_genres["comic"].reason == "Matches your genres: Comedy"
    assert with_genres["mafia"].reason == "Because you liked Heist"


def test_new_users_get_nothing_so_that_the_api_shows_popular_titles(films):
    assert recommend(films) == []
    assert recommend(films, preferred_genres=frozenset({"Comedy"})) == []


# --- Behind the API, with the sample data in PostgreSQL


@pytest.fixture
def api(client, db, monkeypatch):
    run_import(db, Path("data/sample"))
    model = ContentBasedRecommender(lambda: nullcontext(db))
    monkeypatch.setattr(recommendations, "get_recommender", lambda: model)
    client.recommender = model
    return client


def title_id(api, name: str) -> int:
    return api.get("/titles/search", params={"q": name}).json()["items"][0]["id"]


def items(api, path: str, **options) -> list[dict]:
    response = api.get(path, **options)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def test_catalogue_is_loaded_from_the_database(db):
    run_import(db, Path("data/sample"))
    table = load_catalogue(db).set_index("imdb_id")
    assert len(table) == 30
    matrix = table.loc["tt0133093"]
    assert (matrix["name"], matrix["title_type"], matrix["start_year"]) == (
        "The Matrix",
        "movie",
        1999,
    )
    assert matrix["genres"] == ["Action", "Sci-Fi"]
    assert matrix["actors"][0] == "nm0000206 Keanu Reeves"
    popular = [item.title.imdb_id for item in recommendations.popular(db, 30)]
    assert popular == list(table.index)


def write_csv(folder: Path, name: str, rows: list[dict]) -> None:
    pd.DataFrame(rows).to_csv(folder / name, index=False)


def test_awkward_dataset_from_csv_to_recommendation(db, tmp_path):
    """What the final IMDb and MovieLens files will contain, see the dataset contract."""
    empty = dict.fromkeys(
        "original_name start_year end_year runtime_minutes genres external_rating external_votes "
        "movielens_id tmdb_id overview poster_url".split()
    )
    movie = empty | {"title_type": "movie"}
    titles = [
        # Rated in MovieLens; pandas writes the numbers of a column with gaps as 1999.0.
        movie | {"imdb_id": "tt0000001", "name": "Amélie", "genres": "Comedy|Romance"}
        | {"start_year": 2001, "movielens_id": 4973, "external_rating": 8.3, "external_votes": 9},
        # A series, which MovieLens does not have, with a new and longer IMDb id.
        empty | {"imdb_id": "tt12345678", "title_type": "series", "name": "Ameliè returns"}
        | {"genres": "Comedy", "start_year": 2020},
        # Only what is required, and never rated.
        movie | {"imdb_id": "tt0000003", "name": "???"},
        movie | {"imdb_id": "tt0000004", "name": "Crowd", "overview": "Many people, one café."},
        movie | {"imdb_id": "tt0000005", "name": "Alone", "overview": "One person in a CAFE"},
    ]  # fmt: skip
    people = [{"imdb_id": f"nm{n:07}", "name": "John Smith", "birth_year": None} for n in range(30)]
    credit = {"role": "actor", "character_name": None}
    credits = [
        credit
        | {"title_imdb_id": "tt0000004", "person_imdb_id": f"nm{n:07}", "billing_order": n + 1}
        for n in range(20)
    ]
    # In "Crowd" this person is the 20th actor, so not part of the main cast.
    credits.append(
        credit | {"title_imdb_id": "tt0000005", "person_imdb_id": "nm0000019", "billing_order": 1}
    )
    rating = {"source": "movielens", "title_imdb_id": "tt0000001", "score": 9}
    scores = [rating | {"external_user_id": 1, "rated_at": "2020-05-01T12:00:00Z"}]
    for name, rows in (
        ("titles", titles),
        ("persons", people),
        ("title_persons", credits),
        ("external_ratings", scores),
    ):
        write_csv(tmp_path, f"{name}.csv", rows)
    run_import(db, tmp_path)

    model = ContentModel(load_catalogue(db))
    assert model.shape[0] == 5
    (series,) = model.similar_titles("tt0000001", 10)
    assert (series.imdb_id, series.reason) == ("tt12345678", "Shares genres: Comedy")
    assert model.similar_titles("tt0000003", 10) == []
    (alone,) = model.similar_titles("tt0000004", 10)
    assert (alone.imdb_id, alone.reason) == ("tt0000005", "Similar name or story")


def test_api_similar_titles(api):
    fellowship = title_id(api, "Fellowship of the Ring")
    found = items(api, f"/recommendations/similar/{fellowship}")
    assert len(found) == 10
    assert fellowship not in [item["title"]["id"] for item in found]
    first = found[0]
    assert first["title"]["name"] == "The Lord of the Rings: The Return of the King"
    assert first["algorithm"] == "ContentBasedRecommender"
    assert first["reason"] == "Same director: Peter Jackson"
    assert set(first) == {"title", "score", "reason", "algorithm"}


def test_api_similar_titles_finds_series(api):
    found = items(api, f"/recommendations/similar/{title_id(api, 'Breaking Bad')}")
    assert found[0]["title"]["name"] == "The Wire"
    assert {item["title"]["title_type"] for item in found} == {"movie", "series"}


def test_api_similar_titles_limit_and_unknown_id(api):
    path = f"/recommendations/similar/{title_id(api, 'Matrix')}"
    assert len(items(api, path, params={"limit": 3})) == 3
    assert api.get("/recommendations/similar/999999").status_code == 404


def genre_id(api, name: str) -> int:
    return next(genre["id"] for genre in api.get("/genres").json() if genre["name"] == name)


def test_api_new_title_joins_the_model_with_the_next_refresh(api, admin):
    new = {
        "imdb_id": "tt9999999",
        "title_type": "movie",
        "name": "The Matrix Returns",
        "genre_ids": [genre_id(api, "Action"), genre_id(api, "Sci-Fi")],
    }
    created = api.post("/titles", json=new, headers=admin).json()
    path = f"/recommendations/similar/{created['id']}"
    # Until then, the API compares genres in the database.
    assert {item["algorithm"] for item in items(api, path)} == {"genre_similarity"}

    assert api.recommender.refresh() is True
    found = items(api, path)
    assert found[0]["title"]["name"] == "The Matrix"
    assert found[0]["algorithm"] == "ContentBasedRecommender"
    # It is also recommended itself, although nobody has rated it.
    matrix = items(api, f"/recommendations/similar/{title_id(api, 'The Matrix')}")
    assert "The Matrix Returns" in [item["title"]["name"] for item in matrix]


def test_api_deleted_title_disappears_at_once(api, admin):
    path = f"/recommendations/similar/{title_id(api, 'The Matrix')}"
    first = items(api, path)[0]["title"]
    assert api.delete(f"/titles/{first['id']}", headers=admin).status_code == 204
    assert first["id"] not in [item["title"]["id"] for item in items(api, path)]


def test_api_personal_recommendations(api, user):
    first = title_id(api, "Fellowship")
    api.post("/ratings", json={"title_id": first, "score": 10}, headers=user)
    found = items(api, "/recommendations", headers=user)
    assert found[0]["title"]["name"] == "The Lord of the Rings: The Return of the King"
    assert found[0]["reason"].startswith("Because you liked The Lord of the Rings")
    assert first not in [item["title"]["id"] for item in found]
    assert len({item["title"]["id"] for item in found}) == len(found) == 10


def test_api_cold_start_with_genres_shows_what_is_popular_in_them(api, user):
    preferences = {"genre_ids": [genre_id(api, "Comedy")]}
    api.put("/users/me/preferences", json=preferences, headers=user)
    found = items(api, "/recommendations", headers=user)
    # The sample has four comedies. The free places go to other popular titles.
    assert [item["reason"] for item in found[:5]] == ["Popular in Comedy"] * 4 + [
        "Popular with everyone"
    ]
    assert len({item["title"]["id"] for item in found}) == 10


def test_api_cold_start_without_anything_is_popular(api, user):
    personal = items(api, "/recommendations", headers=user)
    assert personal == items(api, "/recommendations/popular")


def test_api_only_dislikes_is_popular(api, user):
    api.post("/ratings", json={"title_id": title_id(api, "Matrix"), "score": 1}, headers=user)
    found = items(api, "/recommendations", headers=user)
    assert {item["algorithm"] for item in found} == {"popularity"}


def test_api_every_change_of_the_user_counts_at_once(api, user):
    def best() -> dict:
        return items(api, "/recommendations", headers=user)[0]

    godfather, friends = title_id(api, "Godfather"), title_id(api, "Friends")
    assert best()["algorithm"] == "popularity"
    api.post("/ratings", json={"title_id": godfather, "score": 10}, headers=user)
    assert best()["reason"] == "Because you liked The Godfather"
    api.put(f"/ratings/{godfather}", json={"score": 2}, headers=user)
    assert best()["algorithm"] == "popularity"
    api.post("/favorites", json={"title_id": friends}, headers=user)
    assert best()["reason"] == "Because you liked Friends"
    api.delete(f"/favorites/{friends}", headers=user)
    assert best()["algorithm"] == "popularity"


def test_api_recommendations_are_private(api, login):
    ana, boris = login("ana"), login("boris")
    api.post("/ratings", json={"title_id": title_id(api, "Matrix"), "score": 10}, headers=ana)
    assert items(api, "/recommendations", headers=ana)[0]["reason"].endswith("The Matrix")
    # Nothing of it reaches another user or a guest.
    assert items(api, "/recommendations", headers=boris) == items(api, "/recommendations/popular")
    assert api.get("/recommendations").status_code == 401
    wrong = {"Authorization": "Bearer not.a.token"}
    assert api.get("/recommendations", headers=wrong).status_code == 401


# --- Keeping the model up to date


def test_model_is_loaded_once_from_settings(monkeypatch):
    # The test database is empty outside of a test transaction: the API must start anyway.
    try:
        monkeypatch.setattr(get_settings(), "recommender", PATH)
        get_recommender.cache_clear()
        assert isinstance(get_recommender(), ContentBasedRecommender)
        assert get_recommender() is get_recommender()
        assert recommender_status() == PATH
    finally:
        monkeypatch.undo()
        get_recommender.cache_clear()


@pytest.fixture
def live(db) -> ContentBasedRecommender:
    run_import(db, Path("data/sample"))
    return ContentBasedRecommender(lambda: nullcontext(db))


def test_nothing_is_built_again_without_a_change(live, db, monkeypatch):
    def forbidden(*_):
        raise AssertionError("the model was built again")

    monkeypatch.setattr(content_based, "ContentModel", forbidden)
    for _ in range(20):
        assert live.similar_titles("tt0133093", 5)
        assert live.recommend_for_user(UserProfile(1, {"tt0133093": 9}), 5)
    assert live.refresh() is False
    # The same files again change nothing, and new votes are not part of the metadata.
    run_import(db, Path("data/sample"))
    db.execute(update(Title).values(vote_count=Title.vote_count + 1, popularity_score=1))
    assert live.refresh() is False


@pytest.mark.parametrize(
    "change",
    [
        update(Title).where(Title.imdb_id == "tt0133093").values(overview="Something else"),
        update(Title).where(Title.imdb_id == "tt0133093").values(start_year=None),
        delete(Title).where(Title.imdb_id == "tt0133093"),
        update(Genre).where(Genre.name == "Drama").values(name="Tragedy"),
        delete(TitleGenre).where(
            TitleGenre.genre_id == select(Genre.id).limit(1).scalar_subquery()
        ),
        update(Person).where(Person.name == "Keanu Reeves").values(name="K. Reeves"),
        delete(TitlePerson).where(TitlePerson.role == PersonRole.WRITER),
    ],
    ids=["overview", "year", "title", "genre name", "genre link", "person", "credit"],
)
def test_every_change_of_the_metadata_is_noticed(live, db, change):
    db.execute(change)
    assert live.refresh() is True
    assert live.refresh() is False


def wait_until(condition) -> None:
    deadline = monotonic() + 5
    while not condition():
        assert monotonic() < deadline, "nothing happened in 5 seconds"
        sleep(0.01)


def test_refresh_runs_in_the_background_when_it_is_time(live, monkeypatch):
    refreshed = Event()
    monkeypatch.setattr(live, "refresh", refreshed.set)
    live.similar_titles("tt0133093", 5)
    assert not refreshed.wait(0.05)  # too early, the model is new
    monkeypatch.setattr(content_based, "REFRESH_SECONDS", 0)
    assert live.similar_titles("tt0133093", 5)
    assert refreshed.wait(5)


def test_failed_refresh_keeps_the_old_model(live, monkeypatch, caplog):
    def broken():
        raise RuntimeError("database is down")

    monkeypatch.setattr(live, "_open_session", broken)
    monkeypatch.setattr(content_based, "REFRESH_SECONDS", 0)
    expected = live._model.similar_titles("tt0133093", 5)
    assert live.similar_titles("tt0133093", 5) == expected
    wait_until(lambda: "keeping the old one" in caplog.text)
    assert live.similar_titles("tt0133093", 5) == expected


def test_parallel_requests_during_refreshes_see_one_complete_model(monkeypatch):
    """Two catalogues take turns. Every answer must belong to one of them."""
    versions = [
        catalogue(a={"genres": ["X"]}, b={"genres": ["X"]}, c={"genres": ["Y"]}),
        catalogue(c={"genres": ["Y"]}, a={"genres": ["Y"]}, d={"genres": ["Z"]}),
    ]
    count = itertools.count()
    monkeypatch.setattr(content_based, "catalogue_version", lambda db: (next(count),))
    monkeypatch.setattr(content_based, "load_catalogue", lambda db: versions[next(count) // 2 % 2])
    live = ContentBasedRecommender(lambda: nullcontext(None))
    allowed = [ids(ContentModel(version).similar_titles("a", 5)) for version in versions]
    assert allowed == [["b"], ["c"]]

    with ThreadPoolExecutor(8) as pool:
        refreshes = [pool.submit(live.refresh) for _ in range(40)]
        answers = list(pool.map(lambda _: ids(live.similar_titles("a", 5)), range(2000)))
    assert all(refresh.result() for refresh in refreshes)
    assert {tuple(answer) for answer in answers} <= {("b",), ("c",)}


# --- Size and speed. The full benchmark is scripts/benchmark_content_based.py.


def test_memory_grows_with_the_titles_and_not_with_their_square():
    small, large = (FeatureSpace(synthetic_catalogue(size)).matrix for size in (500, 2000))
    per_title = small.nnz / 500, large.nnz / 2000
    assert per_title[1] == pytest.approx(per_title[0], rel=0.1)
    assert large.nnz < 0.01 * large.shape[0] * large.shape[1]


def test_requests_stay_fast():
    # About 1 ms on a normal computer. The limit only catches a real regression, such as
    # vectorizing the catalogue for every request.
    model = ContentModel(synthetic_catalogue(2000))
    profile = UserProfile(1, {f"tt{n:07}": n % 10 + 1 for n in range(1, 101)})
    started = perf_counter()
    for number in range(50):
        assert len(model.similar_titles(f"tt{number + 1:07}", 10)) == 10
        assert len(model.recommend_for_user(profile, 10)) == 10
    assert (perf_counter() - started) / 100 < 0.05
