"""Civic Nexus API entrypoint.

Run with ``uvicorn app.main:app``. The application is built by
:func:`create_app` so tests can construct isolated instances with explicit
settings.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    admin,
    auth,
    community,
    complaint_status,
    complaints,
    health,
    notifications,
)
from app.auth.providers import OtpProvider, build_otp_provider
from app.complaints.queue import AnalysisQueue, CeleryAnalysisQueue
from app.complaints.storage import MediaStorage, S3MediaStorage
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging


def create_app(
    settings: Settings | None = None,
    otp_provider: OtpProvider | None = None,
    media_storage: MediaStorage | None = None,
    analysis_queue: AnalysisQueue | None = None,
) -> FastAPI:
    """Build and configure the FastAPI application.

    Args:
        settings: Optional settings override, used by tests.
        otp_provider: Optional OTP delivery override; tests inject a recorder.
        media_storage: Optional object store; tests inject an in-memory recorder.
        analysis_queue: Optional AI queue; tests inject a recorder.

    Returns:
        FastAPI: A configured application instance.

    Raises:
        ValueError: ``OTP_PROVIDER`` names an unknown provider.
    """
    resolved = settings or get_settings()
    configure_logging(resolved.log_level)

    application = FastAPI(
        title="Civic Nexus API",
        description=(
            "Civic complaint API for Davanagere City Corporation. "
            "Complaints outside the Davanagere ward geofence are rejected."
        ),
        version=resolved.app_version,
        docs_url="/docs",
        redoc_url=None,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    # The factory's settings are authoritative for dependencies as well, so tests
    # and alternate environments see exactly the configuration they were given.
    application.dependency_overrides[get_settings] = lambda: resolved

    # One provider instance per application, so the console provider cannot be
    # swapped underneath a running process and tests can read what was sent.
    application.state.otp_provider = otp_provider or build_otp_provider(resolved.otp_provider)
    application.state.media_storage = media_storage or S3MediaStorage(resolved)
    application.state.analysis_queue = analysis_queue or CeleryAnalysisQueue(
        resolved.celery_broker_url, resolved.celery_result_backend
    )

    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(auth.me_router)
    application.include_router(admin.router)
    application.include_router(complaint_status.router)
    application.include_router(complaints.router)
    application.include_router(community.router)
    application.include_router(notifications.router)
    application.include_router(complaints.public_router)
    application.include_router(community.wards_router)
    return application


app = create_app()
