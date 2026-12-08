"""Pydantic request and response models (also drive the OpenAPI docs)."""
from datetime import datetime
from typing import Optional

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
)

from .rules import PostStatus, ReactionValue, Topic


def _require_text(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("must contain non-whitespace text")
    return stripped


# ---------- auth ----------

class Credentials(BaseModel):
    email: EmailStr = Field(examples=["olga@example.com"])
    password: str = Field(min_length=8, max_length=72, examples=["example-test-password"])

    model_config = ConfigDict(
        json_schema_extra={"examples": [{"email": "olga@example.com", "password": "example-test-password"}]}
    )

    @field_validator("email")
    @classmethod
    def _lower(cls, value: str) -> str:
        return value.lower()


class UserOut(BaseModel):
    id: int
    email: EmailStr
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={"examples": [{"id": 1, "email": "olga@example.com", "created_at": "2027-01-01T12:00:00Z"}]},
    )


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Lifetime of the token in seconds")


class AuthorOut(BaseModel):
    id: int
    email: EmailStr

    model_config = ConfigDict(from_attributes=True)


# ---------- posts ----------

class PostCreate(BaseModel):
    title: str = Field(max_length=200, examples=["Cloud computing discussion"])
    body: str = Field(max_length=5000, examples=["What are the advantages of containers?"])
    topics: list[Topic] = Field(min_length=1, examples=[["Tech"]])
    expires_at: AwareDatetime = Field(
        description="Expiry time with an explicit timezone, e.g. 2027-06-01T12:00:00Z",
        examples=["2027-06-01T12:00:00Z"],
    )

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [{
                "title": "Cloud computing discussion",
                "body": "What are the advantages of containers?",
                "topics": ["Tech"],
                "expires_at": "2027-06-01T12:00:00Z",
            }]
        },
    )

    @field_validator("title", "body")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        return _require_text(value)

    @field_validator("topics")
    @classmethod
    def _dedupe(cls, value: list[Topic]) -> list[Topic]:
        seen: list[Topic] = []
        for topic in value:
            if topic not in seen:
                seen.append(topic)
        return seen


class CommentCreate(BaseModel):
    body: str = Field(max_length=2000, examples=["A comment"])

    model_config = ConfigDict(json_schema_extra={"examples": [{"body": "A comment"}]})

    @field_validator("body")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        return _require_text(value)


class CommentOut(BaseModel):
    id: int
    post_id: int
    author: AuthorOut
    body: str
    created_at: datetime


class PostOut(BaseModel):
    id: int
    author: AuthorOut
    title: str
    body: str
    topics: list[Topic]
    created_at: datetime
    expires_at: datetime
    status: PostStatus
    likes: int
    dislikes: int
    comments: list[CommentOut]


class ReactionIn(BaseModel):
    value: ReactionValue = Field(examples=["like"])

    model_config = ConfigDict(json_schema_extra={"examples": [{"value": "like"}]})


class ReactionCounts(BaseModel):
    post_id: int
    likes: int
    dislikes: int
    your_reaction: ReactionValue


class Health(BaseModel):
    status: str
    version: str
    database: str
    time: datetime


class ErrorOut(BaseModel):
    detail: str
