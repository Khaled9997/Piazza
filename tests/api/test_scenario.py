"""Required Piazza scenario TC01-TC20.

Each test is independent: fixtures rebuild the state it needs on a fresh
temporary database, so the tests can run in any order.
"""
from datetime import timedelta

import pytest

from tests.conftest import EMAILS, auth, create_post, login, register

TECH_LIFETIME = timedelta(days=7)
HEALTH_LIFETIME = timedelta(minutes=10)


def react(client, token, post_id, value):
    return client.put(f"/posts/{post_id}/reaction", headers=auth(token), json={"value": value})


def comment(client, token, post_id, body):
    return client.post(f"/posts/{post_id}/comments", headers=auth(token), json={"body": body})


@pytest.fixture
def tech_posts(make_post):
    """TC04-TC06 state: Olga, Nick and Mary each have a live Tech post."""
    return {
        name: make_post(name, title=f"{name.title()}'s Tech post", topics=("Tech",), expires_in=TECH_LIFETIME)
        for name in ("olga", "nick", "mary")
    }


@pytest.fixture
def reacted(client, tokens, tech_posts):
    """TC08-TC09 state."""
    mary_id, nick_id = tech_posts["mary"]["id"], tech_posts["nick"]["id"]
    assert react(client, tokens["nick"], mary_id, "like").status_code == 200
    assert react(client, tokens["olga"], mary_id, "like").status_code == 200
    assert react(client, tokens["nestor"], nick_id, "like").status_code == 200
    assert react(client, tokens["nestor"], mary_id, "dislike").status_code == 200
    return tech_posts


@pytest.fixture
def commented(client, tokens, reacted):
    """TC12 state: Nick and Olga each comment twice on Mary's post."""
    mary_id = reacted["mary"]["id"]
    for name in ("nick", "olga"):
        for n in (1, 2):
            assert comment(client, tokens[name], mary_id, f"{name} comment {n}").status_code == 201
    return reacted


@pytest.fixture
def health_post(client, tokens, make_post):
    """TC14 + TC16 state: Nestor's Health post with a comment from Mary."""
    post = make_post("nestor", title="Nestor's Health post", topics=("Health",), expires_in=HEALTH_LIFETIME)
    assert comment(client, tokens["mary"], post["id"], "Mary on health").status_code == 201
    return post


def test_tc01_four_users_register(client):
    for email in EMAILS.values():
        response = register(client, email)
        assert response.status_code == 201
        body = response.json()
        assert body["email"] == email
        assert "password" not in body and "password_hash" not in body


def test_tc02_four_users_log_in_and_receive_tokens(client):
    for email in EMAILS.values():
        register(client, email)
        response = login(client, email)
        assert response.status_code == 200
        body = response.json()
        assert body["token_type"] == "bearer"
        assert body["access_token"].count(".") == 2


def test_tc03_request_without_token_rejected(client, clock, tokens):
    response = client.post("/posts", json={
        "title": "t", "body": "b", "topics": ["Tech"], "expires_at": "2031-01-01T00:00:00Z"})
    assert response.status_code == 401
    assert client.get("/posts").status_code == 401


def test_tc04_olga_creates_tech_post_with_expiry(client, clock, tokens):
    response = create_post(client, tokens["olga"], clock, topics=("Tech",), expires_in=TECH_LIFETIME)
    assert response.status_code == 201
    post = response.json()
    assert post["author"]["email"] == EMAILS["olga"]
    assert post["topics"] == ["Tech"]
    assert post["status"] == "Live"
    assert post["expires_at"] == (clock.now() + TECH_LIFETIME).isoformat().replace("+00:00", "Z")


def test_tc05_nick_creates_tech_post(client, clock, tokens):
    response = create_post(client, tokens["nick"], clock, topics=("Tech",))
    assert response.status_code == 201
    assert response.json()["author"]["email"] == EMAILS["nick"]


def test_tc06_mary_creates_tech_post(client, clock, tokens):
    response = create_post(client, tokens["mary"], clock, topics=("Tech",))
    assert response.status_code == 201
    assert response.json()["author"]["email"] == EMAILS["mary"]


def test_tc07_tech_browsing_returns_three_posts_without_activity(client, tokens, tech_posts):
    response = client.get("/posts", params={"topic": "Tech"}, headers=auth(tokens["olga"]))
    assert response.status_code == 200
    posts = response.json()
    assert len(posts) == 3
    assert {p["id"] for p in posts} == {p["id"] for p in tech_posts.values()}
    for post in posts:
        assert post["likes"] == 0 and post["dislikes"] == 0 and post["comments"] == []


def test_tc08_nick_and_olga_like_marys_post(client, tokens, tech_posts):
    mary_id = tech_posts["mary"]["id"]
    assert react(client, tokens["nick"], mary_id, "like").json()["likes"] == 1
    response = react(client, tokens["olga"], mary_id, "like")
    assert response.status_code == 200
    assert response.json() == {"post_id": mary_id, "likes": 2, "dislikes": 0, "your_reaction": "like"}


def test_tc09_nestor_likes_nicks_post_and_dislikes_marys(client, tokens, tech_posts):
    first = react(client, tokens["nestor"], tech_posts["nick"]["id"], "like")
    second = react(client, tokens["nestor"], tech_posts["mary"]["id"], "dislike")
    assert first.status_code == 200 and first.json()["likes"] == 1
    assert second.status_code == 200 and second.json()["dislikes"] == 1


def test_tc10_counts_after_reactions(client, tokens, reacted):
    mary = client.get(f"/posts/{reacted['mary']['id']}", headers=auth(tokens["olga"])).json()
    nick = client.get(f"/posts/{reacted['nick']['id']}", headers=auth(tokens["olga"])).json()
    assert (mary["likes"], mary["dislikes"]) == (2, 1)
    assert (nick["likes"], nick["dislikes"]) == (1, 0)


def test_tc11_mary_cannot_like_own_post(client, tokens, reacted):
    response = react(client, tokens["mary"], reacted["mary"]["id"], "like")
    assert response.status_code == 403
    after = client.get(f"/posts/{reacted['mary']['id']}", headers=auth(tokens["mary"])).json()
    assert (after["likes"], after["dislikes"]) == (2, 1)


def test_tc12_nick_and_olga_comment_twice_on_marys_post(client, tokens, reacted):
    mary_id = reacted["mary"]["id"]
    for name in ("nick", "olga"):
        for n in (1, 2):
            response = comment(client, tokens[name], mary_id, f"{name} comment {n}")
            assert response.status_code == 201
            body = response.json()
            assert body["author"]["email"] == EMAILS[name]
            assert body["body"] == f"{name} comment {n}"
            assert body["created_at"]


def test_tc13_browsing_shows_counts_and_comments(client, tokens, commented):
    posts = {p["id"]: p for p in client.get("/posts", params={"topic": "Tech"},
                                             headers=auth(tokens["nestor"])).json()}
    mary = posts[commented["mary"]["id"]]
    assert (mary["likes"], mary["dislikes"]) == (2, 1)
    assert [c["body"] for c in mary["comments"]] == [
        "nick comment 1", "nick comment 2", "olga comment 1", "olga comment 2"]
    nick = posts[commented["nick"]["id"]]
    assert (nick["likes"], nick["dislikes"], nick["comments"]) == (1, 0, [])
    olga = posts[commented["olga"]["id"]]
    assert (olga["likes"], olga["dislikes"], olga["comments"]) == (0, 0, [])


def test_tc14_nestor_creates_health_post(client, clock, tokens):
    response = create_post(client, tokens["nestor"], clock, topics=("Health",), expires_in=HEALTH_LIFETIME)
    assert response.status_code == 201
    assert response.json()["topics"] == ["Health"]


def test_tc15_health_browsing_returns_only_health_post(client, tokens, tech_posts, make_post):
    health = make_post("nestor", topics=("Health",), expires_in=HEALTH_LIFETIME)
    posts = client.get("/posts", params={"topic": "Health"}, headers=auth(tokens["olga"])).json()
    assert [p["id"] for p in posts] == [health["id"]]


def test_tc16_mary_comments_on_nestors_live_health_post(client, tokens, make_post):
    health = make_post("nestor", topics=("Health",), expires_in=HEALTH_LIFETIME)
    response = comment(client, tokens["mary"], health["id"], "Mary on health")
    assert response.status_code == 201


def test_tc17_mary_reaction_after_expiry_rejected(client, clock, tokens, health_post):
    clock.advance(minutes=11)
    response = react(client, tokens["mary"], health_post["id"], "dislike")
    assert response.status_code == 409


def test_tc17b_comment_after_expiry_rejected(client, clock, tokens, health_post):
    clock.advance(minutes=11)
    response = comment(client, tokens["mary"], health_post["id"], "too late")
    assert response.status_code == 409


def test_tc18_expired_health_post_readable_with_comment(client, clock, tokens, health_post):
    clock.advance(minutes=11)
    response = client.get(f"/posts/{health_post['id']}", headers=auth(tokens["olga"]))
    assert response.status_code == 200
    post = response.json()
    assert post["status"] == "Expired"
    assert [c["body"] for c in post["comments"]] == ["Mary on health"]
    expired = client.get("/posts", params={"topic": "Health", "status": "Expired"},
                         headers=auth(tokens["olga"])).json()
    assert [p["id"] for p in expired] == [health_post["id"]]


def test_tc19_expired_sport_browsing_returns_empty_list(client, clock, tokens, commented, health_post):
    clock.advance(minutes=11)
    response = client.get("/posts", params={"topic": "Sport", "status": "Expired"},
                          headers=auth(tokens["olga"]))
    assert response.status_code == 200
    assert response.json() == []


def test_tc20_marys_post_is_most_active_tech_post(client, clock, tokens, commented, health_post):
    clock.advance(minutes=11)  # Health post has expired; Tech posts are still live
    tech_live = client.get("/posts", params={"topic": "Tech", "status": "Live"},
                           headers=auth(tokens["olga"])).json()
    assert len(tech_live) == 3
    response = client.get("/topics/Tech/most-active", headers=auth(tokens["olga"]))
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["id"] == commented["mary"]["id"]
    assert (body[0]["likes"], body[0]["dislikes"]) == (2, 1)
