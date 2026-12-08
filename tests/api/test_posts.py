from datetime import timedelta

import pytest

from tests.conftest import auth, iso

VALID = {"title": "Cloud computing discussion", "body": "What are the advantages of containers?",
         "topics": ["Tech"]}


def post_json(clock, **overrides):
    return {**VALID, "expires_at": iso(clock.now() + timedelta(days=1)), **overrides}


def test_new_post_has_server_generated_fields(client, clock, tokens):
    response = client.post("/posts", headers=auth(tokens["olga"]), json=post_json(clock))
    assert response.status_code == 201
    post = response.json()
    assert isinstance(post["id"], int)
    assert post["created_at"] == iso(clock.now())
    assert (post["likes"], post["dislikes"], post["comments"]) == (0, 0, [])
    assert post["status"] == "Live"


def test_author_comes_from_token_not_request(client, clock, tokens):
    response = client.post("/posts", headers=auth(tokens["olga"]),
                           json=post_json(clock, author_id=999, id=555, created_at="2000-01-01T00:00:00Z"))
    assert response.status_code == 201
    post = response.json()
    assert post["author"]["email"] == "olga@example.com"
    assert post["id"] != 555
    assert post["created_at"] == iso(clock.now())


def test_post_response_has_no_password_hash(client, clock, tokens):
    text = client.post("/posts", headers=auth(tokens["olga"]), json=post_json(clock)).text
    assert "password" not in text


def test_expiry_in_other_timezone_is_stored_in_utc(client, clock, tokens):
    # 2030-01-02T14:00+02:00 == 2030-01-02T12:00Z
    response = client.post("/posts", headers=auth(tokens["olga"]),
                           json=post_json(clock, expires_at="2030-01-02T14:00:00+02:00"))
    assert response.status_code == 201
    assert response.json()["expires_at"] == "2030-01-02T12:00:00Z"


@pytest.mark.parametrize("override", [
    {"title": "   "},
    {"body": ""},
    {"topics": []},
    {"topics": ["Science"]},
    {"topics": ["tech"]},
    {"expires_at": "2031-01-01T12:00:00"},       # no timezone
    {"expires_at": "not-a-date"},
])
def test_invalid_post_data_rejected(client, clock, tokens, override):
    response = client.post("/posts", headers=auth(tokens["olga"]), json=post_json(clock, **override))
    assert response.status_code == 422


@pytest.mark.parametrize("missing", ["title", "body", "topics", "expires_at"])
def test_missing_post_field_rejected(client, clock, tokens, missing):
    data = post_json(clock)
    del data[missing]
    assert client.post("/posts", headers=auth(tokens["olga"]), json=data).status_code == 422


def test_expiry_equal_to_creation_time_rejected(client, clock, tokens):
    response = client.post("/posts", headers=auth(tokens["olga"]),
                           json=post_json(clock, expires_at=iso(clock.now())))
    assert response.status_code == 422


def test_expiry_in_past_rejected(client, clock, tokens):
    response = client.post("/posts", headers=auth(tokens["olga"]),
                           json=post_json(clock, expires_at=iso(clock.now() - timedelta(seconds=1))))
    assert response.status_code == 422


def test_rejected_post_is_not_stored(client, clock, tokens):
    client.post("/posts", headers=auth(tokens["olga"]), json=post_json(clock, title=" "))
    assert client.get("/posts", headers=auth(tokens["olga"])).json() == []


def test_get_missing_post_returns_404(client, tokens):
    assert client.get("/posts/999", headers=auth(tokens["olga"])).status_code == 404


def test_non_integer_post_id_returns_422(client, tokens):
    assert client.get("/posts/abc", headers=auth(tokens["olga"])).status_code == 422


def test_multi_topic_post_appears_under_each_topic(client, tokens, make_post):
    post = make_post("olga", topics=("Tech", "Politics"))
    for topic in ("Tech", "Politics"):
        ids = [p["id"] for p in client.get("/posts", params={"topic": topic},
                                           headers=auth(tokens["nick"])).json()]
        assert ids == [post["id"]]
    assert client.get("/posts", params={"topic": "Sport"}, headers=auth(tokens["nick"])).json() == []


def test_browse_without_filters_returns_all_posts(client, clock, tokens, make_post):
    a = make_post("olga", topics=("Tech",))
    b = make_post("nick", topics=("Sport",), expires_in=timedelta(minutes=1))
    clock.advance(minutes=2)
    ids = [p["id"] for p in client.get("/posts", headers=auth(tokens["mary"])).json()]
    assert ids == [a["id"], b["id"]]


def test_status_filter_without_topic(client, clock, tokens, make_post):
    live = make_post("olga")
    expired = make_post("nick", expires_in=timedelta(minutes=1))
    clock.advance(minutes=2)
    get = lambda s: [p["id"] for p in client.get("/posts", params={"status": s}, headers=auth(tokens["mary"])).json()]
    assert get("Live") == [live["id"]]
    assert get("Expired") == [expired["id"]]


def test_empty_result_is_200_with_empty_list(client, tokens):
    response = client.get("/posts", params={"topic": "Politics"}, headers=auth(tokens["olga"]))
    assert response.status_code == 200 and response.json() == []


@pytest.mark.parametrize("params", [{"status": "live"}, {"status": "Archived"}, {"topic": "Science"}])
def test_invalid_filters_rejected(client, tokens, params):
    assert client.get("/posts", params=params, headers=auth(tokens["olga"])).status_code == 422


def test_any_user_can_read_expired_posts(client, clock, tokens, make_post):
    post = make_post("olga", expires_in=timedelta(minutes=1))
    clock.advance(minutes=5)
    response = client.get(f"/posts/{post['id']}", headers=auth(tokens["nestor"]))
    assert response.status_code == 200 and response.json()["status"] == "Expired"
