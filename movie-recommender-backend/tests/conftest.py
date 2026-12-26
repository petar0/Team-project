"""Tests run on a real PostgreSQL database named <POSTGRES_DB>_test.

It is created automatically. Every test runs in a transaction that is rolled
back, so tests never see each other's data and never touch the real database.
"""

import os

os.environ["POSTGRES_DB"] = os.environ.get("POSTGRES_DB_FOR_TESTS", "movies_test")
os.environ["RECOMMENDER"] = ""
os.environ["ENVIRONMENT"] = "development"
os.environ["JWT_SECRET_KEY"] = "key-used-only-by-the-automatic-tests"

from collections.abc import Callable, Iterator

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import get_settings
from app.core.database import engine, get_db
from app.main import app
from app.models import Genre, Title, User
from app.services.popularity import refresh_popularity


@pytest.fixture(scope="session", autouse=True)
def database() -> Iterator[None]:
    """Create an empty test database with the same migrations as the real one."""
    name = get_settings().postgres_db
    assert name.endswith("_test"), "refusing to delete a database that is not for tests"
    server = create_engine(
        get_settings().database_url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    with server.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    command.upgrade(Config("alembic.ini"), "head")
    yield
    engine.dispose()
    with server.connect() as connection:
        connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
    server.dispose()


@pytest.fixture
def db() -> Iterator[Session]:
    with engine.connect() as connection:
        transaction = connection.begin()
        # commit() inside the application only releases a savepoint.
        session = Session(
            connection, join_transaction_mode="create_savepoint", expire_on_commit=False
        )
        yield session
        session.close()
        transaction.rollback()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    def fresh_db() -> Session:
        db.expire_all()  # each real request starts with a new, empty session
        return db

    app.dependency_overrides[get_db] = fresh_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def titles(db: Session) -> dict[str, Title]:
    """A small catalogue whose correct answers are easy to work out by hand."""
    drama, comedy, scifi = (Genre(name=name) for name in ("Drama", "Comedy", "Sci-Fi"))
    rows = {
        # key: (type, name, year, rating, votes, genres)
        "famous": ("movie", "Famous Drama", 1994, 9.0, 1000, [drama]),
        "space": ("movie", "Space 100%", 2014, 8.0, 800, [drama, scifi]),
        "funny": ("series", "Funny Show", 2005, 8.5, 500, [comedy]),
        "weak": ("movie", "Weak Comedy", 2010, 4.0, 600, [comedy]),
        "perfect": ("movie", "Three Perfect Votes", 2020, 10.0, 3, [scifi]),
        "unrated": ("movie", "Nobody Voted", 2021, None, 0, [drama]),
    }
    result = {}
    for number, (key, (kind, name, year, rating, votes, genres)) in enumerate(rows.items(), 1):
        result[key] = Title(
            imdb_id=f"tt{number:07}",
            title_type=kind,
            name=name,
            start_year=year,
            external_rating=rating,
            external_votes=votes,
            genres=genres,
        )
    db.add_all(result.values())
    refresh_popularity(db)
    db.commit()
    for title in result.values():
        db.refresh(title)
    return result


@pytest.fixture
def login(client: TestClient) -> Callable[[str], dict[str, str]]:
    """Register a user and return the header that logs them in."""

    def _login(name: str) -> dict[str, str]:
        account = {"email": f"{name}@example.com", "username": name, "password": "password123"}
        assert client.post("/auth/register", json=account).status_code == 201
        form = {"username": account["email"], "password": account["password"]}
        token = client.post("/auth/login", data=form).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _login


@pytest.fixture
def user(login) -> dict[str, str]:
    return login("ana")


@pytest.fixture
def admin(login, db: Session) -> dict[str, str]:
    headers = login("boss")
    db.query(User).filter_by(username="boss").one().is_admin = True
    db.commit()
    return headers
