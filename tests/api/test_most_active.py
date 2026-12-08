from datetime import timedelta

import pytest

from tests.conftest import auth


def react(client, token, post_id, value):
    assert client.put(f"/posts/{post_id}/reaction", headers=auth(token),
                      json={"value": value}).status_code == 200


def most_active(client, token, topic="Tech"):
    response = client.get(f"/topics/{topic}/most-active", headers=auth(token))
    assert response.status_code == 200
    return response.json()


def test_empty_topic_returns_empty_list(client, tokens):
    assert most_active(client, tokens["olga"], "Sport") == []


def test_only_expired_posts_returns_empty_list(client, clock, tokens, make_post):
    make_post("olga", expires_in=timedelta(minutes=1))
    clock.advance(minutes=1)
    assert most_active(client, tokens["olga"]) == []


def test_zero_reaction_post_can_be_most_active(client, tokens, make_post):
    post = make_post("olga")
    assert [p["id"] for p in most_active(client, tokens["nick"])] == [post["id"]]


def test_comments_do_not_count(client, tokens, make_post):
    liked = make_post("olga")
    clock_newer_commented = make_post("nick")  # same timestamp, higher id
    react(client, tokens["mary"], liked["id"], "like")
    for n in range(5):
        client.post(f"/posts/{clock_newer_commented['id']}/comments",
                    headers=auth(tokens["mary"]), json={"body": f"c{n}"})
    assert most_active(client, tokens["olga"])[0]["id"] == liked["id"]


def test_dislikes_count_as_activity(client, tokens, make_post):
    a = make_post("olga")
    b = make_post("nick")
    react(client, tokens["mary"], a["id"], "like")
    react(client, tokens["mary"], b["id"], "dislike")
    react(client, tokens["nestor"], b["id"], "dislike")
    assert most_active(client, tokens["olga"])[0]["id"] == b["id"]


def test_tie_goes_to_newest_post(client, clock, tokens, make_post):
    older = make_post("olga")
    clock.advance(seconds=1)
    newer = make_post("nick")
    react(client, tokens["mary"], older["id"], "like")
    react(client, tokens["mary"], newer["id"], "dislike")
    assert most_active(client, tokens["olga"])[0]["id"] == newer["id"]


def test_tie_on_score_and_time_goes_to_lowest_id(client, tokens, make_post):
    first = make_post("olga")
    second = make_post("nick")  # clock not advanced: identical created_at
    assert first["created_at"] == second["created_at"]
    react(client, tokens["mary"], first["id"], "like")
    react(client, tokens["mary"], second["id"], "like")
    assert most_active(client, tokens["olga"])[0]["id"] == first["id"]


def test_expired_post_excluded_even_with_more_activity(client, clock, tokens, make_post):
    busy = make_post("olga", expires_in=timedelta(minutes=5))
    quiet = make_post("nick", expires_in=timedelta(days=1))
    for name in ("nick", "mary", "nestor"):
        react(client, tokens[name], busy["id"], "like")
    clock.advance(minutes=5)
    assert [p["id"] for p in most_active(client, tokens["olga"])] == [quiet["id"]]


def test_multi_topic_post_ranked_in_each_topic(client, tokens, make_post):
    post = make_post("olga", topics=("Tech", "Health"))
    assert most_active(client, tokens["nick"], "Health")[0]["id"] == post["id"]
    assert most_active(client, tokens["nick"], "Tech")[0]["id"] == post["id"]


@pytest.mark.parametrize("topic", ["tech", "Science"])
def test_invalid_topic_rejected(client, tokens, topic):
    response = client.get(f"/topics/{topic}/most-active", headers=auth(tokens["olga"]))
    assert response.status_code == 422
