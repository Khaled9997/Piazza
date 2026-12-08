from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import rules
from ..deps import get_current_user, get_db, get_now
from ..models import Comment, Post, PostTopic, Reaction, User
from ..rules import PostStatus, Topic
from ..schemas import (
    CommentCreate,
    CommentOut,
    ErrorOut,
    PostCreate,
    PostOut,
    ReactionCounts,
    ReactionIn,
)

router = APIRouter(tags=["posts"])

AUTH_ERRORS = {401: {"model": ErrorOut, "description": "Missing, invalid or expired token"}}
NOT_FOUND = {404: {"model": ErrorOut, "description": "Post not found"}}
EXPIRED = {409: {"model": ErrorOut, "description": "Post has expired"}}


def _load_options():
    return (
        selectinload(Post.author),
        selectinload(Post.topics),
        selectinload(Post.reactions),
        selectinload(Post.comments).selectinload(Comment.author),
    )


def counts(post: Post) -> tuple[int, int]:
    likes = sum(1 for r in post.reactions if r.value == rules.ReactionValue.LIKE.value)
    dislikes = sum(1 for r in post.reactions if r.value == rules.ReactionValue.DISLIKE.value)
    return likes, dislikes


def comment_out(comment: Comment) -> CommentOut:
    return CommentOut(
        id=comment.id,
        post_id=comment.post_id,
        author={"id": comment.author.id, "email": comment.author.email},
        body=comment.body,
        created_at=comment.created_at,
    )


def post_out(post: Post, now: datetime) -> PostOut:
    likes, dislikes = counts(post)
    return PostOut(
        id=post.id,
        author={"id": post.author.id, "email": post.author.email},
        title=post.title,
        body=post.body,
        topics=[t.topic for t in post.topics],
        created_at=post.created_at.astimezone(timezone.utc),
        expires_at=post.expires_at.astimezone(timezone.utc),
        status=rules.post_status(post.expires_at, now),
        likes=likes,
        dislikes=dislikes,
        comments=[comment_out(c) for c in post.comments],
    )


def get_post_or_404(db: Session, post_id: int) -> Post:
    post = db.scalar(select(Post).where(Post.id == post_id).options(*_load_options()))
    if post is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Post not found")
    return post


def query_posts(db: Session, now: datetime, topic: Optional[Topic] = None,
                post_status: Optional[PostStatus] = None) -> list[Post]:
    stmt = select(Post).options(*_load_options()).order_by(Post.id)
    if topic is not None:
        stmt = stmt.where(Post.id.in_(select(PostTopic.post_id).where(PostTopic.topic == topic.value)))
    if post_status is PostStatus.LIVE:
        stmt = stmt.where(Post.expires_at > now)
    elif post_status is PostStatus.EXPIRED:
        stmt = stmt.where(Post.expires_at <= now)
    return list(db.scalars(stmt))


@router.post(
    "/posts",
    response_model=PostOut,
    status_code=status.HTTP_201_CREATED,
    responses={**AUTH_ERRORS, 422: {"description": "Invalid post data"}},
    summary="Create a post",
)
def create_post(
    data: PostCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    now: datetime = Depends(get_now),
) -> PostOut:
    if data.expires_at <= now:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "expires_at must be later than the creation time",
        )
    post = Post(
        author_id=user.id,  # author always comes from the verified token
        title=data.title,
        body=data.body,
        created_at=now,
        expires_at=data.expires_at.astimezone(timezone.utc),
        topics=[PostTopic(topic=t.value, position=i) for i, t in enumerate(data.topics)],
    )
    db.add(post)
    db.commit()
    return post_out(get_post_or_404(db, post.id), now)


@router.get(
    "/posts",
    response_model=list[PostOut],
    responses=AUTH_ERRORS,
    summary="Browse posts, optionally by topic and status",
)
def list_posts(
    topic: Optional[Topic] = Query(None, description="Politics, Health, Sport or Tech"),
    status_filter: Optional[PostStatus] = Query(None, alias="status", description="Live or Expired"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
    now: datetime = Depends(get_now),
) -> list[PostOut]:
    return [post_out(p, now) for p in query_posts(db, now, topic, status_filter)]


@router.get(
    "/posts/{post_id}",
    response_model=PostOut,
    responses={**AUTH_ERRORS, **NOT_FOUND},
    summary="Retrieve one post",
)
def get_post(
    post_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
    now: datetime = Depends(get_now),
) -> PostOut:
    return post_out(get_post_or_404(db, post_id), now)


@router.put(
    "/posts/{post_id}/reaction",
    response_model=ReactionCounts,
    responses={
        **AUTH_ERRORS,
        403: {"model": ErrorOut, "description": "Authors cannot react to their own posts"},
        **NOT_FOUND,
        **EXPIRED,
    },
    summary="Set or replace the current user's reaction",
)
def set_reaction(
    post_id: int,
    data: ReactionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    now: datetime = Depends(get_now),
) -> ReactionCounts:
    post = get_post_or_404(db, post_id)
    try:
        rules.ensure_can_react(post.author_id, user.id, post.expires_at, now)
    except rules.PostExpiredError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Post has expired")
    except rules.SelfReactionError:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Authors cannot react to their own posts")

    existing = db.scalar(
        select(Reaction).where(Reaction.post_id == post.id, Reaction.user_id == user.id)
    )
    change = rules.reaction_change(existing.value if existing else None, data.value.value)
    if change is rules.ReactionChange.CREATED:
        db.add(Reaction(post_id=post.id, user_id=user.id, value=data.value.value, updated_at=now))
    elif change is rules.ReactionChange.SWITCHED:
        existing.value = data.value.value
        existing.updated_at = now
    db.commit()

    db.expire(post)
    likes, dislikes = counts(get_post_or_404(db, post.id))
    return ReactionCounts(post_id=post.id, likes=likes, dislikes=dislikes, your_reaction=data.value)


@router.post(
    "/posts/{post_id}/comments",
    response_model=CommentOut,
    status_code=status.HTTP_201_CREATED,
    responses={**AUTH_ERRORS, **NOT_FOUND, **EXPIRED},
    summary="Add a comment",
)
def add_comment(
    post_id: int,
    data: CommentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    now: datetime = Depends(get_now),
) -> CommentOut:
    post = get_post_or_404(db, post_id)
    try:
        rules.ensure_can_comment(post.expires_at, now)
    except rules.PostExpiredError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Post has expired")
    comment = Comment(post_id=post.id, author_id=user.id, body=data.body, created_at=now)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment_out(comment)
