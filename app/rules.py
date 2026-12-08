"""Piazza business rules as pure functions.

Keeping the rules free of FastAPI and SQLAlchemy lets the unit tests call
them directly, and keeps the route handlers short.
"""
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Iterable, Optional


class Topic(str, Enum):
    POLITICS = "Politics"
    HEALTH = "Health"
    SPORT = "Sport"
    TECH = "Tech"


class PostStatus(str, Enum):
    LIVE = "Live"
    EXPIRED = "Expired"


class ReactionValue(str, Enum):
    LIKE = "like"
    DISLIKE = "dislike"


class ReactionChange(str, Enum):
    CREATED = "created"      # user had no reaction; one is added
    UNCHANGED = "unchanged"  # same reaction repeated; counts stay the same
    SWITCHED = "switched"    # like <-> dislike; previous reaction replaced


class PostExpiredError(Exception):
    """Interaction attempted on an expired post (HTTP 409)."""


class SelfReactionError(Exception):
    """Author attempted to react to their own post (HTTP 403)."""


def is_expired(expires_at: datetime, now: datetime) -> bool:
    """A post is expired when current time >= expiry time."""
    return now >= expires_at


def post_status(expires_at: datetime, now: datetime) -> PostStatus:
    return PostStatus.EXPIRED if is_expired(expires_at, now) else PostStatus.LIVE


def ensure_can_comment(expires_at: datetime, now: datetime) -> None:
    if is_expired(expires_at, now):
        raise PostExpiredError()


def ensure_can_react(author_id: int, user_id: int, expires_at: datetime, now: datetime) -> None:
    """Check expiry before the self-reaction rule, as the brief requires."""
    if is_expired(expires_at, now):
        raise PostExpiredError()
    if author_id == user_id:
        raise SelfReactionError()


def reaction_change(previous: Optional[str], new: str) -> ReactionChange:
    if previous is None:
        return ReactionChange.CREATED
    if previous == new:
        return ReactionChange.UNCHANGED
    return ReactionChange.SWITCHED


def apply_reaction(likes: int, dislikes: int, previous: Optional[str], new: str) -> tuple[int, int]:
    """Return the counts after a user's reaction changes from previous to new."""
    change = reaction_change(previous, new)
    if change is ReactionChange.UNCHANGED:
        return likes, dislikes
    if previous == ReactionValue.LIKE.value:
        likes -= 1
    elif previous == ReactionValue.DISLIKE.value:
        dislikes -= 1
    if new == ReactionValue.LIKE.value:
        likes += 1
    else:
        dislikes += 1
    return likes, dislikes


def activity_score(likes: int, dislikes: int) -> int:
    """Comments deliberately do not count."""
    return likes + dislikes


@dataclass(frozen=True)
class PostActivity:
    post_id: int
    created_at: datetime
    likes: int
    dislikes: int

    @property
    def score(self) -> int:
        return activity_score(self.likes, self.dislikes)


def ranking_key(item: PostActivity):
    # Highest score first, then newest creation time, then lowest id.
    return (-item.score, -item.created_at.timestamp(), item.post_id)


def most_active(candidates: Iterable[PostActivity]) -> Optional[PostActivity]:
    """Return the most-active candidate, or None if there are none."""
    ordered = sorted(candidates, key=ranking_key)
    return ordered[0] if ordered else None
