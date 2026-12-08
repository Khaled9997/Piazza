from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.clock import ManualClock
from app.config import ConfigError, Settings
from app.security import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

T0 = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)
SETTINGS = Settings(database_path=":memory:", jwt_secret="s" * 40, jwt_expire_minutes=30)


def test_password_hash_is_not_plaintext_and_verifies():
    hashed = hash_password("example-test-password")
    assert hashed != "example-test-password"
    assert verify_password("example-test-password", hashed)
    assert not verify_password("wrong-password", hashed)


def test_same_password_hashes_differently_each_time():
    assert hash_password("example-test-password") != hash_password("example-test-password")


def test_token_round_trip_returns_user_id():
    token = create_access_token(42, SETTINGS, T0)
    assert decode_access_token(token, SETTINGS, T0 + timedelta(minutes=29)) == 42


def test_token_rejected_exactly_at_expiry():
    token = create_access_token(42, SETTINGS, T0)
    with pytest.raises(InvalidTokenError):
        decode_access_token(token, SETTINGS, T0 + timedelta(minutes=30))


def test_token_signed_with_other_secret_rejected():
    other = Settings(database_path=":memory:", jwt_secret="o" * 40)
    token = create_access_token(42, other, T0)
    with pytest.raises(InvalidTokenError):
        decode_access_token(token, SETTINGS, T0)


def test_token_without_expiry_rejected():
    token = jwt.encode({"sub": "42"}, SETTINGS.jwt_secret, algorithm="HS256")
    with pytest.raises(InvalidTokenError):
        decode_access_token(token, SETTINGS, T0)


def test_garbage_token_rejected():
    with pytest.raises(InvalidTokenError):
        decode_access_token("not.a.jwt", SETTINGS, T0)


def test_short_secret_rejected_by_config():
    with pytest.raises(ConfigError):
        Settings(database_path="x.db", jwt_secret="short").validate()


def test_manual_clock_requires_timezone():
    with pytest.raises(ValueError):
        ManualClock(datetime(2030, 1, 1))
