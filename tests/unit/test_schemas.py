import pytest
from pydantic import ValidationError

from app.schemas import CommentCreate, Credentials, PostCreate, ReactionIn

VALID = {"title": "T", "body": "B", "topics": ["Tech"], "expires_at": "2030-06-01T12:00:00Z"}


def test_valid_post_accepted():
    post = PostCreate(**VALID)
    assert post.expires_at.utcoffset().total_seconds() == 0


@pytest.mark.parametrize("field", ["title", "body"])
@pytest.mark.parametrize("value", ["", "   ", "\n\t"])
def test_blank_title_or_body_rejected(field, value):
    with pytest.raises(ValidationError):
        PostCreate(**{**VALID, field: value})


def test_empty_topic_list_rejected():
    with pytest.raises(ValidationError):
        PostCreate(**{**VALID, "topics": []})


@pytest.mark.parametrize("topic", ["tech", "Science", ""])
def test_unknown_or_misspelt_topic_rejected(topic):
    with pytest.raises(ValidationError):
        PostCreate(**{**VALID, "topics": [topic]})


def test_duplicate_topics_are_collapsed():
    assert [t.value for t in PostCreate(**{**VALID, "topics": ["Tech", "Tech", "Health"]}).topics] == ["Tech", "Health"]


def test_expiry_without_timezone_rejected():
    with pytest.raises(ValidationError):
        PostCreate(**{**VALID, "expires_at": "2030-06-01T12:00:00"})


@pytest.mark.parametrize("value", ["", "   "])
def test_blank_comment_rejected(value):
    with pytest.raises(ValidationError):
        CommentCreate(body=value)


@pytest.mark.parametrize("value", ["love", "LIKE", ""])
def test_invalid_reaction_value_rejected(value):
    with pytest.raises(ValidationError):
        ReactionIn(value=value)


def test_email_is_normalised_to_lower_case():
    assert Credentials(email="Olga@Example.com", password="example-test-password").email == "olga@example.com"
