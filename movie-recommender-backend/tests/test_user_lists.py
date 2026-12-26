import pytest


def test_rating_life_cycle(client, user, titles):
    title_id = titles["famous"].id
    path = f"/ratings/{title_id}"
    body = {"title_id": title_id, "score": 8}
    assert client.post("/ratings", json=body, headers=user).status_code == 201
    assert client.post("/ratings", json=body, headers=user).status_code == 409
    assert client.put(path, json={"score": 3}, headers=user).json()["score"] == 3
    listed = client.get("/ratings", headers=user).json()
    assert (listed["total"], listed["items"][0]["score"]) == (1, 3)
    assert client.delete(path, headers=user).status_code == 204
    assert client.get(path, headers=user).status_code == 404
    assert client.put(path, json={"score": 3}, headers=user).status_code == 404


@pytest.mark.parametrize("score", [0, 11, 7.5, "8", None, True])
def test_score_must_be_a_whole_number_from_1_to_10(client, user, titles, score):
    body = {"title_id": titles["famous"].id, "score": score}
    assert client.post("/ratings", json=body, headers=user).status_code == 422


def test_rating_changes_the_average_of_the_title(client, user, titles):
    title_id = titles["perfect"].id  # 3 votes of 10
    path = f"/ratings/{title_id}"

    def average() -> tuple[float, int]:
        title = client.get(f"/titles/{title_id}").json()
        return title["average_rating"], title["vote_count"]

    created = client.post("/ratings", json={"title_id": title_id, "score": 2}, headers=user)
    assert created.json()["title"]["average_rating"] == average()[0] == 8  # (30 + 2) / 4
    client.put(path, json={"score": 6}, headers=user)
    assert average() == (9, 4)
    client.delete(path, headers=user)
    assert average() == (10, 3)


@pytest.mark.parametrize("name", ["watchlist", "favorites"])
def test_list_life_cycle(client, user, titles, name):
    title_id = titles["famous"].id
    body = {"title_id": title_id}
    assert client.post(f"/{name}", json=body, headers=user).status_code == 201
    assert client.post(f"/{name}", json=body, headers=user).status_code == 409
    items = client.get(f"/{name}", headers=user).json()["items"]
    assert [item["title"]["name"] for item in items] == ["Famous Drama"]
    assert client.delete(f"/{name}/{title_id}", headers=user).status_code == 204
    assert client.delete(f"/{name}/{title_id}", headers=user).status_code == 404
    assert client.get(f"/{name}", headers=user).json()["total"] == 0


@pytest.mark.parametrize("name", ["watchlist", "favorites", "ratings"])
def test_unknown_title_cannot_be_added(client, user, name):
    body = {"title_id": 999999, "score": 5}
    assert client.post(f"/{name}", json=body, headers=user).status_code == 404


def test_users_cannot_see_or_change_each_other(client, login, titles):
    ana, marko = login("ana"), login("marko")
    title_id = titles["famous"].id
    for name in ("ratings", "watchlist", "favorites"):
        client.post(f"/{name}", json={"title_id": title_id, "score": 9}, headers=ana)
        assert client.get(f"/{name}", headers=marko).json()["total"] == 0
        assert client.delete(f"/{name}/{title_id}", headers=marko).status_code == 404
        assert client.get(f"/{name}", headers=ana).json()["total"] == 1
    assert client.put(f"/ratings/{title_id}", json={"score": 1}, headers=marko).status_code == 404
    assert client.get(f"/ratings/{title_id}", headers=ana).json()["score"] == 9


def test_deleting_a_title_removes_it_from_the_lists(client, user, admin, titles):
    title_id = titles["famous"].id
    for name in ("ratings", "watchlist", "favorites"):
        client.post(f"/{name}", json={"title_id": title_id, "score": 9}, headers=user)
    assert client.delete(f"/titles/{title_id}", headers=admin).status_code == 204
    for name in ("ratings", "watchlist", "favorites"):
        assert client.get(f"/{name}", headers=user).json()["total"] == 0
