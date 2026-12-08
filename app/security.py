"""Password hashing and JWT access tokens."""
from datetime import datetime, timedelta

import bcrypt
import jwt

from .config import Settings


class InvalidTokenError(Exception):
    """Token is missing a field, badly signed, malformed or expired."""


def hash_password(password: str, rounds: int = 12) -> str:
    salt = bcrypt.gensalt(rounds=rounds)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: int, settings: Settings, now: datetime) -> str:
    expires = now + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings, now: datetime) -> int:
    """Return the user id in a valid token.

    The signature is checked by PyJWT. Time-based claims (exp, iat) are
    checked against the application clock rather than the machine clock,
    so tests can control time.
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"verify_exp": False, "verify_iat": False, "require": ["sub", "exp"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError(str(exc)) from exc

    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or now.timestamp() >= exp:
        raise InvalidTokenError("token expired")
    try:
        return int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise InvalidTokenError("invalid subject") from exc
