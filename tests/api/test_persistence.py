"""Stored data must survive closing and reopening the application."""
from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import auth, create_post, login, register


def test_data_survives_application_restart(settings, clock):
    first_app = create_app(settings=settings, clock=clock)
    with TestClient(first_app) as client:
        register(client, "olga@example.com")
        register(client, "nick@example.com")
        olga = login(client, "olga@example.com").json()["access_token"]
        nick = login(client, "nick@example.com").json()["access_token"]
        post = create_post(client, olga, clock, title="Persisted post").json()
        client.put(f"/posts/{post['id']}/reaction", headers=auth(nick), json={"value": "like"})
        client.post(f"/posts/{post['id']}/comments", headers=auth(nick), json={"body": "Still here?"})
    # Leaving the `with` block runs shutdown and disposes the engine.

    second_app = create_app(settings=settings, clock=clock)
    with TestClient(second_app) as client:
        token = login(client, "olga@example.com").json()["access_token"]  # user persisted
        reloaded = client.get(f"/posts/{post['id']}", headers=auth(token))
        assert reloaded.status_code == 200
        body = reloaded.json()
        assert body["title"] == "Persisted post"
        assert body["likes"] == 1
        assert [c["body"] for c in body["comments"]] == ["Still here?"]


def test_token_still_valid_after_restart_with_same_secret(settings, clock):
    with TestClient(create_app(settings=settings, clock=clock)) as client:
        register(client, "olga@example.com")
        token = login(client, "olga@example.com").json()["access_token"]
    with TestClient(create_app(settings=settings, clock=clock)) as client:
        assert client.get("/posts", headers=auth(token)).status_code == 200


def test_each_test_gets_a_fresh_database(client, tokens):
    # If databases leaked between tests, posts from other tests would appear here.
    assert client.get("/posts", headers=auth(tokens["olga"])).json() == []
