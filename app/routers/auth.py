from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import Settings
from ..deps import get_db, get_now, get_settings
from ..models import User
from ..schemas import Credentials, ErrorOut, Token, UserOut
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

# A real hash of a random password, so failed logins for unknown emails
# take about as long as failed logins for known ones.
_DUMMY_HASH = hash_password("not-a-real-password-placeholder")


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": ErrorOut, "description": "Email already registered"}},
    summary="Register a user",
)
def register(
    credentials: Credentials,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> User:
    if db.scalar(select(User).where(User.email == credentials.email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(
        email=credentials.email,
        password_hash=hash_password(credentials.password, settings.bcrypt_rounds),
        created_at=now,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # concurrent registration of the same email
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    return user


@router.post(
    "/login",
    response_model=Token,
    responses={401: {"model": ErrorOut, "description": "Incorrect email or password"}},
    summary="Log in and receive a JWT access token",
)
def login(
    credentials: Credentials,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> Token:
    user = db.scalar(select(User).where(User.email == credentials.email))
    stored_hash = user.password_hash if user else _DUMMY_HASH
    if not verify_password(credentials.password, stored_hash) or user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(
        access_token=create_access_token(user.id, settings, now),
        expires_in=settings.jwt_expire_minutes * 60,
    )
