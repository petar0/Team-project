def test_update_profile(client, user):
    data = {"email": "new@example.com", "username": "new-ana"}
    assert client.put("/users/me", json=data, headers=user).status_code == 200
    profile = client.get("/users/me", headers=user).json()
    assert (profile["email"], profile["username"]) == ("new@example.com", "new-ana")


def test_profile_can_keep_its_own_values_but_not_take_others(client, login):
    ana, _ = login("ana"), login("marko")
    own = {"email": "ana@example.com", "username": "ana"}
    assert client.put("/users/me", json=own, headers=ana).status_code == 200
    taken = own | {"username": "marko"}
    assert client.put("/users/me", json=taken, headers=ana).status_code == 409


def test_preferences_are_replaced(client, user, titles):
    genres = {genre["name"]: genre["id"] for genre in client.get("/genres").json()}
    for names in (["Drama", "Comedy"], ["Sci-Fi"], []):
        body = {"genre_ids": [genres[name] for name in names]}
        assert client.put("/users/me/preferences", json=body, headers=user).status_code == 200
        saved = client.get("/users/me/preferences", headers=user).json()["genres"]
        assert {genre["name"] for genre in saved} == set(names)


def test_unknown_genre_is_a_bad_request(client, user):
    response = client.put("/users/me/preferences", json={"genre_ids": [999, 10**12]}, headers=user)
    assert response.status_code == 400
    assert "999" in response.json()["detail"]
