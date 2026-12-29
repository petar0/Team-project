import pytest

from app.core.config import get_settings
from app.recommenders.base import Recommendation
from app.recommenders.example import GenreOverlapRecommender
from app.recommenders.registry import get_recommender, recommender_status
from app.services import recommendations


def titles_in(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [item["title"]["name"] for item in response.json()["items"]]


def test_popularity_formula(titles):
    # C = (9 + 8 + 8.5 + 4 + 10) / 5 and m = 75th percentile of 3, 500, 600, 800, 1000
    c, m = 7.9, 800
    assert titles["famous"].popularity_score == pytest.approx((1000 * 9 + m * c) / (1000 + m))
    assert titles["unrated"].popularity_score == pytest.approx(c)


def test_popular_needs_many_votes_not_only_a_high_average(client, titles):
    order = titles_in(client.get("/recommendations/popular"))
    assert order[0] == "Famous Drama"
    assert order.index("Three Perfect Votes") > order.index("Funny Show")
    assert "Nobody Voted" not in order


def test_popular_filters(client, titles):
    params = {"genre": "Comedy", "title_type": "movie"}
    assert titles_in(client.get("/recommendations/popular", params=params)) == ["Weak Comedy"]


def test_recommendations_follow_favourite_genres(client, user, titles):
    comedy = titles["funny"].genres[0].id
    client.put("/users/me/preferences", json={"genre_ids": [comedy]}, headers=user)
    order = titles_in(client.get("/recommendations", params={"limit": 3}, headers=user))
    # Both comedies first, then the most popular of the rest.
    assert order == ["Funny Show", "Weak Comedy", "Famous Drama"]


def test_recommendations_skip_known_titles(client, user, titles):
    client.post("/ratings", json={"title_id": titles["famous"].id, "score": 9}, headers=user)
    client.post("/favorites", json={"title_id": titles["space"].id}, headers=user)
    order = titles_in(client.get("/recommendations", headers=user))
    assert order and not {"Famous Drama", "Space 100%"} & set(order)


def test_similar_titles_share_genres(client, titles):
    order = titles_in(client.get(f"/recommendations/similar/{titles['famous'].id}"))
    # "Nobody Voted" has exactly the same genre, "Space 100%" shares one of two.
    assert order == ["Nobody Voted", "Space 100%"]
    assert client.get("/recommendations/similar/999999").status_code == 404


class FakeAlgorithm:
    """Returns good, repeated, unknown, invalid and already seen titles."""

    def recommend_for_user(self, profile, limit):
        self.profile = profile
        return [
            Recommendation("tt0000004", 0.9, "Because of you"),
            Recommendation("tt0000004", 0.1, "Repeated"),
            Recommendation("tt9999999", 0.8, "Not in the database"),
            Recommendation("tt0000005", float("nan"), "Not a number"),
            Recommendation("tt0000001", 0.7, "Already rated"),
        ]

    def similar_titles(self, imdb_id, limit):
        raise RuntimeError("broken model")


def test_custom_algorithm_is_used_and_checked(client, user, titles, monkeypatch):
    algorithm = FakeAlgorithm()
    monkeypatch.setattr(recommendations, "get_recommender", lambda: algorithm)
    client.post("/ratings", json={"title_id": titles["famous"].id, "score": 9}, headers=user)
    response = client.get("/recommendations", params={"limit": 2}, headers=user)
    first, second = response.json()["items"]
    assert (first["title"]["name"], first["reason"]) == ("Weak Comedy", "Because of you")
    assert first["algorithm"] == "FakeAlgorithm"
    assert second["algorithm"] == "popularity"  # fills the free place
    assert algorithm.profile.ratings == {"tt0000001": 9}


def test_broken_algorithm_falls_back(client, titles, monkeypatch):
    monkeypatch.setattr(recommendations, "get_recommender", FakeAlgorithm)
    response = client.get(f"/recommendations/similar/{titles['famous'].id}")
    assert response.json()["items"][0]["algorithm"] == "genre_similarity"


def test_close_scores_keep_the_order_of_the_algorithm(client, user, titles, monkeypatch):
    # All four are 0.11 in the answer, where scores have two decimals.
    scores = {"tt0000004": 0.114, "tt0000002": 0.112, "tt0000003": 0.112, "tt0000001": 0.108}

    class CloseScores:
        def recommend_for_user(self, profile, limit):
            return [Recommendation(imdb_id, score, "") for imdb_id, score in scores.items()]

    monkeypatch.setattr(recommendations, "get_recommender", CloseScores)
    response = client.get("/recommendations", params={"limit": 4}, headers=user)
    assert [item["title"]["imdb_id"] for item in response.json()["items"]] == list(scores)


def test_algorithm_is_loaded_from_settings(monkeypatch):
    settings = get_settings()
    try:
        for path, loaded in (
            ("app.recommenders.example:GenreOverlapRecommender", True),
            ("app.recommenders.missing:Nothing", False),
        ):
            monkeypatch.setattr(settings, "recommender", path)
            get_recommender.cache_clear()
            assert isinstance(get_recommender(), GenreOverlapRecommender) is loaded
            assert recommender_status().startswith("failed") is not loaded
    finally:
        monkeypatch.undo()
        get_recommender.cache_clear()


def test_example_algorithm():
    similar = GenreOverlapRecommender().similar_titles("tt0133093", 3)
    assert similar[0].imdb_id == "tt0103064"  # The Matrix and Terminator 2: Action, Sci-Fi
