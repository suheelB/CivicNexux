"""Health endpoint for the AI service."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Body returned by ``GET /health``."""

    status: Literal["ok"] = Field(description="Always 'ok' when the process is serving traffic.")
    service: str = Field(description="Service name.")
    version: str = Field(description="Running application version.")
    model_version: str = Field(description="Version label of the configured vision model.")
    model_available: bool = Field(
        description="Whether the ONNX model file exists on disk. Liveness does not depend on it."
    )


@router.get("/health", response_model=HealthResponse, summary="Liveness probe")
def health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    """Return liveness status plus whether the vision model artefact is present.

    Args:
        settings: Injected AI service settings.

    Returns:
        HealthResponse: Status payload for probes and the admin dashboard.
    """
    return HealthResponse(
        status="ok",
        service=settings.service_name,
        version=settings.app_version,
        model_version=settings.ai_model_version,
        model_available=Path(settings.onnx_model_path).is_file(),
    )
