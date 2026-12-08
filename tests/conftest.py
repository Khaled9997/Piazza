"""Shared fixtures.

Every test gets its own temporary SQLite file (pytest's tmp_path) and its own
ManualClock, so tests never touch the development database and do not depend
on execution order.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.clock import ManualClock
from app.config import Settings
from app.main import create_app

START = datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
TEST_SECRET = "test-secret-not-for-production-0123456789abcdef"
PASSWORD = "example-test-password"
EMAILS = {
    "olga": "olga@example.com",
    "nick": "nick@example.com",
    "mary": "mary@example.com",
    "nestor": "nestor@example.com",
}


def pytest_collection_modifyitems(items):
    """Mark tests as unit or api from their folder, so -m unit / -m api works."""
    for item in items:
        parts = Path(str(item.fspath)).parts
        if "unit" in parts:
            item.add_marker(pytest.mark.unit)
        elif "api" in parts:
            item.add_marker(pytest.mark.api)


@pytest.fixture
def clock() -> ManualClock:
    return ManualClock(START)


@pytest.fixture
def db_path(tmp_path) -> Path:
    return tmp_path / "piazza-test.db"


@pytest.fixture
def settings(db_path) -> Settings:
    return Settings(database_path=str(db_path), jwt_secret=TEST_SECRET, jwt_expire_minutes=60,
                    bcrypt_rounds=4)  # low cost keeps tests fast; production uses 12


@pytest.fixture
def client(settings, clock):
    app = create_app(settings=settings, clock=clock)
    with TestClient(app) as test_client:
        yield test_client


# ---------- helpers ----------

def iso(dt: datetime) -> str:
    return dt.isoformat().replace("+00:00", "Z")


def register(client, email, password=PASSWORD):
    return client.post("/auth/register", json={"email": email, "password": password})


def login(client, email, password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def create_post(client, token, clock, *, title="A title", body="A body",
                topics=("Tech",), expires_in=timedelta(days=7)):
    return client.post(
        "/posts",
        headers=auth(token),
        json={
            "title": title,
            "body": body,
            "topics": list(topics),
            "expires_at": iso(clock.now() + expires_in),
        },
    )


@pytest.fixture
def tokens(client) -> dict:
    """Register and log in Olga, Nick, Mary and Nestor; return their tokens."""
    result = {}
    for name, email in EMAILS.items():
        assert register(client, email).status_code == 201
        response = login(client, email)
        assert response.status_code == 200
        result[name] = response.json()["access_token"]
    return result


@pytest.fixture
def make_post(client, clock, tokens):
    """Factory: make_post('mary', topics=('Tech',), expires_in=...) -> post JSON."""
    def _make(user, **kwargs):
        response = create_post(client, tokens[user], clock, **kwargs)
        assert response.status_code == 201, response.text
        return response.json()
    return _make
