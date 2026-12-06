"""Request and response models for ``POST /analyze``.

The request is multipart (photos plus form fields), so only the response is a
Pydantic model. Field names are the contract the API service's Celery task reads:
``category_detected``, ``category_match``, ``severity_band``, ``score_0_100``,
``reason``, ``confidence``, ``model_version`` - plus the additive fields the
dashboard needs (``reason_kn``, ``reason_codes``, ``cues``, ``components``).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.vision.types import SeverityBand, VisionCategory


class ErrorBody(BaseModel):
    """Error body shared by every refusal, mirroring the API's ``code`` convention."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(description="Stable machine-readable reason.")
    detail: str = Field(default="", description="Developer-facing explanation, not for citizens.")


class AnalyzeResponse(BaseModel):
    """One verdict. Decision support only: an officer may override all of it."""

    model_config = ConfigDict(extra="forbid")

    category_detected: VisionCategory = Field(description="Category the model picked.")
    category_match: bool = Field(
        description="True when the detection agrees with the category the citizen chose."
    )
    severity_band: SeverityBand = Field(description="Low, medium, high or critical.")
    score_0_100: int = Field(ge=0, le=100, description="Severity score.")
    reason: str = Field(description="One-line reason, English.")
    reason_kn: str = Field(default="", description="The same one-line reason in Kannada.")
    reason_codes: list[str] = Field(
        default_factory=list,
        description="Machine-readable reasons, most important first.",
    )
    confidence: float = Field(ge=0.0, le=1.0, description="How sure the model is, 0-1.")
    model_version: str = Field(description="Model that produced this verdict.")
    cues: dict[str, float] = Field(
        default_factory=dict,
        description="Measured severity cues (size, depth, pile volume, overflow, water).",
    )
    components: dict[str, float] = Field(
        default_factory=dict,
        description="Points contributed by vision and each context feature.",
    )
