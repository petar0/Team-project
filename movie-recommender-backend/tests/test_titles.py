import pytest

NEW_TITLE = {
    "imdb_id": "tt7654321",
    "title_type": "movie",
    "name": "New Movie",
    "start_year": 2024,
}


def names(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [item["name"] for item in response.json()["items"]]


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"title_type": "series"}, {"Funny Show"}),
        ({"genre": "comedy"}, {"Funny Show", "Weak Comedy"}),
        ({"genre": ["Comedy", "Sci-Fi"], "year_from": 2011}, {"Space 100%", "Three Perfect Votes"}),
        ({"year_from": 2005, "year_to": 2010}, {"Funny Show", "Weak Comedy"}),
        ({"min_rating": 8.5}, {"Famous Drama", "Funny Show", "Three Perfect Votes"}),
        ({"max_rating": 5}, {"Weak Comedy"}),
        ({"genre": "Western"}, set()),
    ],
)
def test_filters(client, titles, params, expected):
    assert set(names(client.get("/titles", params=params))) == expected


def test_sorting(client, titles):
    by_name = names(client.get("/titles", params={"sort_by": "name"}))
    assert by_name == sorted(by_name)
    newest = names(client.get("/titles", params={"sort_by": "year"}))
    assert newest[0] == "Nobody Voted"
    # A title without a rating is last in both directions.
    for order in ("asc", "desc"):
        rated = names(client.get("/titles", params={"sort_by": "rating", "order": order}))
        assert rated[-1] == "Nobody Voted"


def test_pages_cover_everything_once(client, titles):
    seen = []
    for page in (1, 2, 3):
        response = client.get("/titles", params={"page": page, "page_size": 4})
        assert (response.json()["total"], response.json()["pages"]) == (6, 2)
        seen += names(response)
    assert len(seen) == len(set(seen)) == 6


def test_search_ignores_case_and_combines_with_filters(client, titles):
    assert names(client.get("/titles/search", params={"q": "COMEDY"})) == ["Weak Comedy"]
    found = names(client.get("/titles/search", params={"q": "a", "title_type": "movie"}))
    assert "Funny Show" not in found and "Famous Drama" in found


def test_search_shows_the_popular_one_of_equal_names_first(client, db, titles):
    """As with Titanic from 1953 and Titanic from 1997."""
    titles["weak"].name = titles["famous"].name = "Same Name"
    db.commit()
    found = client.get("/titles/search", params={"q": "same name"}).json()["items"]
    assert [item["id"] for item in found] == [titles["famous"].id, titles["weak"].id]
    # Also when the more popular title was added later.
    titles["weak"].popularity_score = 9.9
    db.commit()
    found = client.get("/titles/search", params={"q": "same name"}).json()["items"]
    assert found[0]["id"] == titles["weak"].id


def test_search_treats_percent_as_text(client, titles):
    assert names(client.get("/titles/search", params={"q": "%"})) == ["Space 100%"]


@pytest.mark.parametrize(
    ("path", "params", "status"),
    [
        ("/titles", {"year_from": 2010, "year_to": 2000}, 400),
        ("/titles", {"min_rating": 9, "max_rating": 2}, 400),
        ("/titles", {"page": 0}, 422),
        ("/titles", {"page_size": 101}, 422),
        ("/titles", {"title_type": "podcast"}, 422),
        ("/titles/search", {}, 422),
        ("/titles/search", {"q": "   "}, 422),
        ("/titles/search", {"q": "a\x00"}, 400),
        ("/titles/abc", {}, 422),
        ("/titles/99999999999", {}, 422),
        ("/titles/999999", {}, 404),
    ],
)
def test_wrong_requests(client, titles, path, params, status):
    response = client.get(path, params=params)
    assert response.status_code == status
    assert isinstance(response.json()["detail"], str)


def test_admin_manages_titles(client, admin, titles):
    drama = titles["famous"].genres[0].id
    created = client.post("/titles", json=NEW_TITLE | {"genre_ids": [drama]}, headers=admin)
    assert created.status_code == 201
    path = f"/titles/{created.json()['id']}"
    assert [genre["name"] for genre in client.get(path).json()["genres"]] == ["Drama"]

    changed = NEW_TITLE | {"name": "Renamed", "external_rating": 7, "external_votes": 50}
    updated = client.put(path, json=changed, headers=admin).json()
    assert (updated["name"], updated["genres"]) == ("Renamed", [])
    assert (updated["average_rating"], updated["vote_count"]) == (7, 50)

    assert client.delete(path, headers=admin).status_code == 204
    assert client.get(path).status_code == 404


def test_normal_user_cannot_change_titles(client, user, titles):
    path = f"/titles/{titles['famous'].id}"
    assert client.post("/titles", json=NEW_TITLE, headers=user).status_code == 403
    assert client.put(path, json=NEW_TITLE, headers=user).status_code == 403
    assert client.delete(path, headers=user).status_code == 403


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"imdb_id": "tt0000001"}, 409),
        ({"genre_ids": [999]}, 400),
        ({"end_year": 1999}, 422),
        ({"poster_url": "javascript:alert(1)"}, 422),
    ],
)
def test_invalid_title_is_refused(client, admin, titles, change, status):
    assert client.post("/titles", json=NEW_TITLE | change, headers=admin).status_code == status
