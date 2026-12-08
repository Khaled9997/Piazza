"""Reactions and comments: repeats, switches, self-reaction, expiry, 404s."""
from datetime import timedelta

import pytest

from tests.conftest import auth


def react(client, token, post_id, value):
    return client.put(f"/posts/{post_id}/reaction", headers=auth(token), json={"value": value})


def comment(client, token, post_id, body):
    return client.post(f"/posts/{post_id}/comments", headers=auth(token), json={"body": body})


@pytest.fixture
def post(make_post):
    return make_post("mary", expires_in=timedelta(minutes=10))


def test_repeated_like_does_not_increase_count(client, tokens, post):
    react(client, tokens["nick"], post["id"], "like")
    response = react(client, tokens["nick"], post["id"], "like")
    assert response.status_code == 200
    assert (response.json()["likes"], response.json()["dislikes"]) == (1, 0)


def test_switch_like_to_dislike_replaces_reaction(client, tokens, post, settings):
    react(client, tokens["nick"], post["id"], "like")
    response = react(client, tokens["nick"], post["id"], "dislike")
    assert (response.json()["likes"], response.json()["dislikes"]) == (0, 1)
    import sqlite3
    with sqlite3.connect(settings.database_path) as conn:
        rows = conn.execute("SELECT value FROM reactions WHERE post_id = ?", (post["id"],)).fetchall()
    assert rows == [("dislike",)]  # one row per user per post


def test_switch_dislike_to_like(client, tokens, post):
    react(client, tokens["nick"], post["id"], "dislike")
    response = react(client, tokens["nick"], post["id"], "like")
    assert (response.json()["likes"], response.json()["dislikes"]) == (1, 0)


@pytest.mark.parametrize("payload", [{"value": "love"}, {"value": "LIKE"}, {}, {"value": None}])
def test_invalid_reaction_value_rejected(client, tokens, post, payload):
    response = client.put(f"/posts/{post['id']}/reaction", headers=auth(tokens["nick"]), json=payload)
    assert response.status_code == 422


def test_reaction_on_missing_post_returns_404(client, tokens):
    assert react(client, tokens["nick"], 999, "like").status_code == 404


def test_self_reaction_on_missing_post_returns_404_not_403(client, tokens):
    assert react(client, tokens["mary"], 999, "like").status_code == 404


def test_self_reaction_on_expired_post_returns_409_not_403(client, clock, tokens, post):
    clock.advance(minutes=10)
    assert react(client, tokens["mary"], post["id"], "like").status_code == 409


def test_self_dislike_rejected(client, tokens, post):
    assert react(client, tokens["mary"], post["id"], "dislike").status_code == 403


def test_repeated_reaction_on_expired_post_rejected(client, clock, tokens, post):
    react(client, tokens["nick"], post["id"], "like")
    clock.advance(minutes=10)
    assert react(client, tokens["nick"], post["id"], "like").status_code == 409
    after = client.get(f"/posts/{post['id']}", headers=auth(tokens["nick"])).json()
    assert after["likes"] == 1  # existing reaction preserved


def test_author_may_comment_on_own_live_post(client, tokens, post):
    assert comment(client, tokens["mary"], post["id"], "My own comment").status_code == 201


def test_user_may_add_multiple_comments(client, tokens, post):
    for n in range(3):
        assert comment(client, tokens["nick"], post["id"], f"c{n}").status_code == 201
    assert len(client.get(f"/posts/{post['id']}", headers=auth(tokens["nick"])).json()["comments"]) == 3


def test_comment_records_author_content_and_time(client, clock, tokens, post):
    body = comment(client, tokens["nick"], post["id"], "  Hello  ").json()
    assert body["author"]["email"] == "nick@example.com"
    assert body["body"] == "Hello"
    assert body["created_at"] == clock.now().isoformat().replace("+00:00", "Z")


@pytest.mark.parametrize("text", ["", "   ", "\n"])
def test_empty_comment_rejected(client, tokens, post, text):
    assert comment(client, tokens["nick"], post["id"], text).status_code == 422


def test_comment_on_missing_post_returns_404(client, tokens):
    assert comment(client, tokens["nick"], 999, "hello").status_code == 404


# ---------- expiry boundary through the API ----------

def test_interactions_allowed_immediately_before_expiry(client, clock, tokens, post):
    clock.advance(minutes=10, microseconds=-1)
    assert react(client, tokens["nick"], post["id"], "like").status_code == 200
    assert comment(client, tokens["nick"], post["id"], "just in time").status_code == 201
    assert client.get(f"/posts/{post['id']}", headers=auth(tokens["nick"])).json()["status"] == "Live"


def test_interactions_rejected_exactly_at_expiry(client, clock, tokens, post):
    clock.advance(minutes=10)
    assert react(client, tokens["nick"], post["id"], "like").status_code == 409
    assert comment(client, tokens["nick"], post["id"], "too late").status_code == 409
    assert client.get(f"/posts/{post['id']}", headers=auth(tokens["nick"])).json()["status"] == "Expired"


def test_interactions_rejected_after_expiry(client, clock, tokens, post):
    clock.advance(minutes=30)
    assert react(client, tokens["nick"], post["id"], "dislike").status_code == 409
    assert comment(client, tokens["nick"], post["id"], "way too late").status_code == 409
