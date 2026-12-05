"""Engine and session helpers.

Only scripts and jobs create sessions here; FastAPI request handlers will use
their own dependency in a later chunk.
"""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings


def create_db_engine(settings: Settings | None = None) -> Engine:
    """Create a pooled engine for the configured database.

    Args:
        settings: Optional settings override; defaults to the process settings.

    Returns:
        Engine: An engine using ``psycopg`` (SQLAlchemy 2 style).
    """
    resolved = settings or get_settings()
    return create_engine(resolved.database_url, pool_pre_ping=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return a session factory bound to ``engine``.

    Args:
        engine: Engine to bind sessions to.

    Returns:
        sessionmaker: Factory producing ``Session`` objects.
    """
    return sessionmaker(bind=engine, expire_on_commit=False)


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the process-wide engine (created once, pooled)."""
    return create_db_engine()


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding one database session per request.

    The session is closed when the request ends; endpoints decide when to commit.
    """
    session = create_session_factory(get_engine())()
    try:
        yield session
    finally:
        session.close()
