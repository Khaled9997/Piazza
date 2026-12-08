"""FastAPI dependencies: database session, clock, settings, current user."""
from collections.abc import Iterator
from datetime import datetime

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import Settings
from .models import User
from .security import InvalidTokenError, decode_access_token

bearer_scheme = HTTPBearer(auto_error=False, description="JWT from POST /auth/login")


def get_db(request: Request) -> Iterator[Session]:
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_now(request: Request) -> datetime:
    """Current UTC time for this request, from the application clock."""
    return request.app.state.clock.now()


def _unauthorised(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorised("Not authenticated")
    try:
        user_id = decode_access_token(credentials.credentials, settings, now)
    except InvalidTokenError:
        raise _unauthorised("Invalid or expired token")
    user = db.get(User, user_id)
    if user is None:
        raise _unauthorised("Invalid or expired token")
    return user
