from datetime import timedelta

import jwt
import pytest

from tests.conftest import TEST_SECRET, auth, login, register


def test_duplicate_registration_rejected(client):
    assert register(client, "olga@example.com").status_code == 201
    assert register(client, "olga@example.com").status_code == 409


def test_duplicate_registration_is_case_insensitive(client):
    register(client, "olga@example.com")
    assert register(client, "OLGA@Example.com").status_code == 409


def test_password_hash_stored_not_plaintext(client, settings):
    import sqlite3
    register(client, "olga@example.com", "example-test-password")
    with sqlite3.connect(settings.database_path) as conn:
        stored = conn.execute("SELECT password_hash FROM users").fetchone()[0]
    assert stored != "example-test-password"
    assert stored.startswith("$2")


@pytest.mark.parametrize("payload", [
    {"email": "not-an-email", "password": "example-test-password"},
    {"email": "olga@example.com", "password": "short"},
    {"email": "olga@example.com"},
    {},
])
def test_invalid_registration_data_rejected(client, payload):
    assert client.post("/auth/register", json=payload).status_code == 422


def test_login_wrong_password_rejected(client):
    register(client, "olga@example.com")
    assert login(client, "olga@example.com", "wrong-password-123").status_code == 401


def test_login_unknown_email_rejected(client):
    assert login(client, "nobody@example.com").status_code == 401


def test_missing_token_rejected(client):
    assert client.get("/posts").status_code == 401


def test_invalid_token_rejected(client):
    assert client.get("/posts", headers=auth("not.a.token")).status_code == 401


def test_non_bearer_scheme_rejected(client, tokens):
    response = client.get("/posts", headers={"Authorization": f"Basic {tokens['olga']}"})
    assert response.status_code == 401


def test_token_with_wrong_signature_rejected(client, clock, tokens):
    forged = jwt.encode({"sub": "1", "exp": int((clock.now() + timedelta(hours=1)).timestamp())},
                        "a-different-secret-that-is-long-enough!!", algorithm="HS256")
    assert client.get("/posts", headers=auth(forged)).status_code == 401


def test_token_for_unknown_user_rejected(client, clock):
    token = jwt.encode({"sub": "999", "exp": int((clock.now() + timedelta(hours=1)).timestamp())},
                       TEST_SECRET, algorithm="HS256")
    assert client.get("/posts", headers=auth(token)).status_code == 401


def test_expired_token_rejected(client, clock, tokens):
    assert client.get("/posts", headers=auth(tokens["olga"])).status_code == 200
    clock.advance(minutes=60)  # test settings issue 60-minute tokens
    assert client.get("/posts", headers=auth(tokens["olga"])).status_code == 401


@pytest.mark.parametrize("method,path", [
    ("get", "/posts"), ("get", "/posts/1"), ("post", "/posts"),
    ("put", "/posts/1/reaction"), ("post", "/posts/1/comments"),
    ("get", "/topics/Tech/most-active"),
])
def test_all_business_endpoints_require_token(client, method, path):
    assert getattr(client, method)(path).status_code == 401


def test_public_endpoints_need_no_token(client):
    assert client.get("/health").status_code == 200
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200
