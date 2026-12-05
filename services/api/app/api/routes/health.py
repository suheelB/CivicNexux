"""Health endpoint.

Deliberately dependency-free: it reports that the process can serve HTTP. A
separate readiness check (database, Redis, MinIO) will be added with the first
feature that needs those connections.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Body returned by ``GET /health``."""

    status: Literal["ok"] = Field(description="Always 'ok' when the process is serving traffic.")
    service: str = Field(description="Service name, so probes can tell services apart.")
    version: str = Field(description="Running application version.")


@router.get("/health", response_model=HealthResponse, summary="Liveness probe")
def health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    """Return the API liveness status.

    Returns:
        HealthResponse: ``{"status": "ok", "service": "...", "version": "..."}``.
    """
    return HealthResponse(status="ok", service=settings.service_name, version=settings.app_version)
