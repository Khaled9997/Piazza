from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import rules
from ..deps import get_current_user, get_db, get_now
from ..models import User
from ..rules import PostStatus, Topic
from ..schemas import PostOut
from .posts import AUTH_ERRORS, counts, post_out, query_posts

router = APIRouter(tags=["topics"])


@router.get(
    "/topics/{topic}/most-active",
    response_model=list[PostOut],
    responses=AUTH_ERRORS,
    summary="Most-active live post in a topic (list of zero or one post)",
    description=(
        "Activity = likes + dislikes (comments do not count). Ties go to the "
        "newest creation time, then the lowest post id. Returns [] when the "
        "topic has no live posts."
    ),
)
def most_active(
    topic: Topic,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
    now: datetime = Depends(get_now),
) -> list[PostOut]:
    live_posts = {p.id: p for p in query_posts(db, now, topic, PostStatus.LIVE)}
    candidates = []
    for post in live_posts.values():
        likes, dislikes = counts(post)
        candidates.append(rules.PostActivity(post.id, post.created_at, likes, dislikes))
    winner = rules.most_active(candidates)
    return [] if winner is None else [post_out(live_posts[winner.post_id], now)]
