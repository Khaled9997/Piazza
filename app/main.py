"""Application factory.

Run with:  uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000

Using a factory (rather than a module-level `app`) means importing this module
never opens a database, so tests can build an app against a temporary file.
"""
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI

from . import __version__
from .clock import Clock, SystemClock
from .config import Settings, load_settings
from .database import Base, make_engine, make_session_factory
from .routers import auth, health, posts, topics

DESCRIPTION = """
Piazza is a discussion API. Registered users publish posts under topics
(Politics, Health, Sport, Tech), react with likes or dislikes and comment.
Posts expire at their `expires_at` time; expired posts stay readable but
accept no new reactions or comments.

Authenticate with `POST /auth/login`, then click **Authorize** and paste the
`access_token`.
"""


def create_app(settings: Optional[Settings] = None, clock: Optional[Clock] = None) -> FastAPI:
    settings = (settings or load_settings()).validate()
    clock = clock or SystemClock()

    engine = make_engine(settings.database_path)
    Base.metadata.create_all(engine)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        engine.dispose()

    app = FastAPI(title="Piazza API", version=__version__, description=DESCRIPTION, lifespan=lifespan)
    app.state.settings = settings
    app.state.clock = clock
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)

    app.include_router(auth.router)
    app.include_router(posts.router)
    app.include_router(topics.router)
    app.include_router(health.router)
    return app
