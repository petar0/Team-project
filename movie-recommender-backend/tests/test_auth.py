from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import get_settings
from app.models import User

ACCOUNT = {"email": "Ana@Example.com", "username": "ana", "password": "password123"}


def test_register_hides_and_hashes_the_password(client, db):
    response = client.post("/auth/register", json=ACCOUNT)
    assert response.status_code == 201
    assert response.json()["email"] == "ana@example.com"
    assert "password" not in response.text
    stored = db.query(User).one().hashed_password
    assert stored.startswith("$argon2") and "password123" not in stored


def test_nobody_can_register_as_admin(client):
    response = client.post("/auth/register", json=ACCOUNT | {"is_admin": True})
    assert response.json()["is_admin"] is False


@pytest.mark.parametrize(
    "change", [{"username": "other"}, {"email": "other@example.com", "username": "ANA"}]
)
def test_email_and_username_are_unique(client, change):
    client.post("/auth/register", json=ACCOUNT)
    assert client.post("/auth/register", json=ACCOUNT | change).status_code == 409


@pytest.mark.parametrize(
    ("field", "value"), [("email", "not-an-email"), ("password", "short"), ("username", "a b")]
)
def test_invalid_registration_names_the_field(client, field, value):
    response = client.post("/auth/register", json=ACCOUNT | {field: value})
    assert response.status_code == 422
    assert [error["field"] for error in response.json()["errors"]] == [field]
    assert value not in response.text


def test_login_is_not_case_sensitive_for_email(client):
    client.post("/auth/register", json=ACCOUNT)
    form = {"username": "ANA@example.com", "password": ACCOUNT["password"]}
    assert client.post("/auth/login", data=form).status_code == 200


def test_wrong_password_and_unknown_email_look_the_same(client):
    client.post("/auth/register", json=ACCOUNT)
    wrong = client.post("/auth/login", data={"username": ACCOUNT["email"], "password": "x"})
    unknown = client.post("/auth/login", data={"username": "no@example.com", "password": "x"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/users/me"),
        ("PUT", "/users/me"),
        ("GET", "/users/me/preferences"),
        ("PUT", "/users/me/preferences"),
        ("GET", "/ratings"),
        ("POST", "/ratings"),
        ("GET", "/ratings/1"),
        ("PUT", "/ratings/1"),
        ("DELETE", "/ratings/1"),
        ("GET", "/watchlist"),
        ("POST", "/watchlist"),
        ("DELETE", "/watchlist/1"),
        ("GET", "/favorites"),
        ("POST", "/favorites"),
        ("DELETE", "/favorites/1"),
        ("GET", "/recommendations"),
        ("POST", "/titles"),
        ("PUT", "/titles/1"),
        ("DELETE", "/titles/1"),
    ],
)
def test_private_endpoints_need_a_login(client, method, path):
    assert client.request(method, path).status_code == 401


def _token(key: str, minutes: int, subject: str = "1") -> str:
    expires = datetime.now(UTC) + timedelta(minutes=minutes)
    return jwt.encode({"sub": subject, "exp": expires}, key, algorithm="HS256")


def test_bad_tokens_are_rejected(client, user):
    key = get_settings().jwt_secret_key
    tokens = {
        "garbage": "abc",
        "expired": _token(key, -1),
        "other key": _token("another-key-that-is-long-enough-to-use", 5),
        "deleted user": _token(key, 5, "999999"),
        "not a number": _token(key, 5, "ana"),
    }
    for reason, token in tokens.items():
        response = client.get("/users/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401, reason
