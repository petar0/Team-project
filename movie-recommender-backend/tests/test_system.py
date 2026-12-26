from app.core.config import EXAMPLE_JWT_KEY, Settings


def test_health(client):
    assert client.get("/health").json() == {
        "status": "ok",
        "database": "ok",
        "recommender": "built-in",
    }


def test_cors_allows_only_the_frontend(client):
    allowed = client.get("/genres", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    other = client.get("/genres", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in other.headers


def test_example_key_is_refused_in_production():
    try:
        Settings(environment="production", jwt_secret_key=EXAMPLE_JWT_KEY)
    except ValueError as exc:
        assert "JWT_SECRET_KEY must be changed" in str(exc)
    else:
        raise AssertionError("production started with the public example key")
