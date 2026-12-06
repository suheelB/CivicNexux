"""Pydantic request and response models for the AI service."""

from __future__ import annotations

from app.api.schemas.analyze import AnalyzeResponse, ErrorBody

__all__ = ["AnalyzeResponse", "ErrorBody"]
