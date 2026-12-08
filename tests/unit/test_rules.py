from datetime import datetime, timedelta, timezone

import pytest

from app import rules
from app.rules import PostActivity, PostStatus, ReactionChange

T0 = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)
TINY = timedelta(microseconds=1)


# ---------- expiry boundary ----------

def test_post_is_live_immediately_before_expiry():
    assert rules.is_expired(T0, T0 - TINY) is False
    assert rules.post_status(T0, T0 - TINY) is PostStatus.LIVE


def test_post_is_expired_exactly_at_expiry():
    assert rules.is_expired(T0, T0) is True
    assert rules.post_status(T0, T0) is PostStatus.EXPIRED


def test_post_is_expired_after_expiry():
    assert rules.is_expired(T0, T0 + timedelta(hours=1)) is True


def test_expiry_compares_instants_across_timezones():
    expiry_in_plus_two = datetime(2030, 1, 1, 14, 0, tzinfo=timezone(timedelta(hours=2)))  # 12:00Z
    assert rules.is_expired(expiry_in_plus_two, T0) is True
    assert rules.is_expired(expiry_in_plus_two, T0 - TINY) is False


# ---------- interaction permissions ----------

def test_reaction_on_expired_post_is_rejected_before_self_reaction_rule():
    with pytest.raises(rules.PostExpiredError):
        rules.ensure_can_react(author_id=1, user_id=1, expires_at=T0, now=T0)


def test_author_cannot_react_to_own_live_post():
    with pytest.raises(rules.SelfReactionError):
        rules.ensure_can_react(author_id=1, user_id=1, expires_at=T0, now=T0 - TINY)


def test_other_user_can_react_to_live_post():
    rules.ensure_can_react(author_id=1, user_id=2, expires_at=T0, now=T0 - TINY)


def test_comment_rejected_on_expired_post():
    with pytest.raises(rules.PostExpiredError):
        rules.ensure_can_comment(expires_at=T0, now=T0)


# ---------- reaction transitions ----------

@pytest.mark.parametrize(
    "previous,new,expected",
    [
        (None, "like", ReactionChange.CREATED),
        (None, "dislike", ReactionChange.CREATED),
        ("like", "like", ReactionChange.UNCHANGED),
        ("dislike", "dislike", ReactionChange.UNCHANGED),
        ("like", "dislike", ReactionChange.SWITCHED),
        ("dislike", "like", ReactionChange.SWITCHED),
    ],
)
def test_reaction_change(previous, new, expected):
    assert rules.reaction_change(previous, new) is expected


def test_first_like_increments_likes():
    assert rules.apply_reaction(0, 0, None, "like") == (1, 0)


def test_repeated_like_does_not_change_counts():
    assert rules.apply_reaction(1, 0, "like", "like") == (1, 0)


def test_switch_like_to_dislike_replaces_reaction():
    assert rules.apply_reaction(1, 0, "like", "dislike") == (0, 1)


def test_switch_dislike_to_like_replaces_reaction():
    assert rules.apply_reaction(2, 1, "dislike", "like") == (3, 0)


# ---------- ranking ----------

def test_activity_score_is_likes_plus_dislikes():
    assert rules.activity_score(2, 1) == 3


def test_most_active_picks_highest_score():
    a = PostActivity(1, T0, likes=1, dislikes=0)
    b = PostActivity(2, T0 - timedelta(hours=1), likes=2, dislikes=1)
    assert rules.most_active([a, b]) == b


def test_tie_on_score_goes_to_newest_post():
    older = PostActivity(1, T0, 1, 1)
    newer = PostActivity(2, T0 + timedelta(seconds=1), 2, 0)
    assert rules.most_active([older, newer]) == newer


def test_tie_on_score_and_time_goes_to_lowest_id():
    first = PostActivity(7, T0, 1, 0)
    second = PostActivity(3, T0, 0, 1)
    assert rules.most_active([first, second]).post_id == 3


def test_zero_reaction_post_can_be_most_active():
    only = PostActivity(1, T0, 0, 0)
    assert rules.most_active([only]) == only


def test_no_candidates_returns_none():
    assert rules.most_active([]) is None
