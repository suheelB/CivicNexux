"""The API's client for the AI service and the job that stores its verdict."""

from __future__ import annotations

from app.ai.analysis import (
    FALLBACK_REASON_EN,
    FALLBACK_REASON_KN,
    FALLBACK_SCORE,
    AnalysisContext,
    AnalysisOutcome,
    analyse_complaint,
    build_context,
)
from app.ai.client import AiServiceError, post_analyze
from app.ai.schemas import AnalyzeResponse

__all__ = [
    "FALLBACK_REASON_EN",
    "FALLBACK_REASON_KN",
    "FALLBACK_SCORE",
    "AiServiceError",
    "AnalysisContext",
    "AnalysisOutcome",
    "AnalyzeResponse",
    "analyse_complaint",
    "build_context",
    "post_analyze",
]
