"""The verdict model the API parses from ``POST /analyze``.

This mirrors ``services/ai``'s response contract. ``extra="ignore"`` is deliberate:
the AI service may add fields (a new cue, a new component) without a coordinated
release here, and an API that rejected unknown keys would turn a harmless addition
into a failed analysis.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ComplaintCategory, Severity


class AnalyzeResponse(BaseModel):
    """One AI verdict, exactly as the analysis task stores it."""

    model_config = ConfigDict(extra="ignore")

    category_detected: ComplaintCategory = Field(description="Category the model picked.")
    category_match: bool = Field(description="Whether it agrees with the citizen's choice.")
    severity_band: Severity = Field(description="Low, medium, high or critical.")
    score_0_100: int = Field(ge=0, le=100, description="Severity score.")
    reason: str = Field(description="One-line reason, English.")
    reason_kn: str = Field(default="", description="The same reason in Kannada.")
    reason_codes: list[str] = Field(default_factory=list, description="Machine-readable reasons.")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Model confidence.")
    model_version: str = Field(default="", description="Model that produced the verdict.")
    cues: dict[str, float] = Field(default_factory=dict, description="Measured vision cues.")
    components: dict[str, float] = Field(
        default_factory=dict, description="Points contributed by vision and context."
    )
