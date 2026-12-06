"""Civic Nexus AI service entrypoint.

Run with ``uvicorn app.main:app``. AI output is decision support only: the API
and the admin dashboard treat it as a suggestion that a human can override.
"""

from __future__ import annotations

from fastapi import FastAPI

from app.api.routes import analyze, health
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the AI FastAPI application.

    Args:
        settings: Optional settings override, used by tests.

    Returns:
        FastAPI: A configured application instance.
    """
    resolved = settings or get_settings()
    configure_logging(resolved.log_level)

    application = FastAPI(
        title="Civic Nexus AI",
        description=(
            "Decision-support service: photo category verification, severity scoring "
            "and bilingual (Kannada/English) complaint text. Not a public endpoint."
        ),
        version=resolved.app_version,
        docs_url="/docs",
        redoc_url=None,
    )
    # The factory's settings are authoritative for dependencies as well, so tests
    # and alternate environments see exactly the configuration they were given.
    application.dependency_overrides[get_settings] = lambda: resolved

    application.include_router(health.router)
    application.include_router(analyze.router)
    return application


app = create_app()
