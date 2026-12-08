from datetime import datetime

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text

from .. import __version__
from ..deps import get_now
from ..schemas import Health

router = APIRouter(tags=["health"])


@router.get("/health", response_model=Health, summary="Check application health")
def health(request: Request, now: datetime = Depends(get_now)) -> Health:
    try:
        with request.app.state.engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_state = "ok"
    except Exception:  # pragma: no cover - reported, not raised
        db_state = "unavailable"
    return Health(status="ok", version=__version__, database=db_state, time=now)
