"""AI service settings.

Configuration comes from environment variables (see the repository-root
``.env.example``). Model artefacts are mounted or baked into the image; no model
binary or API key is committed.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

AI_SERVICE_NAME = "civic-nexus-ai"


class Settings(BaseSettings):
    """Runtime configuration for the AI microservice."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    environment: str = "development"
    log_level: str = "INFO"
    app_version: str = "0.1.0"
    service_name: str = AI_SERVICE_NAME

    # --- Vision model -----------------------------------------------------
    # Which model /analyze runs: "auto" (the ONNX file if it exists, otherwise the
    # heuristic stand-in), "onnx" or "heuristic".
    vision_model: str = "auto"
    # Trained artefact, mounted or baked into the image. Never committed.
    onnx_model_path: str = "/models/vision.onnx"
    ai_model_version: str = "unversioned"
    # Optional JSON list giving the class order of the trained file. Empty means
    # app.vision.registry.DEFAULT_LABELS. See docs/ML_PLAN.md.
    vision_labels_path: str = ""
    # Development convenience: a broken artefact downgrades to the heuristic model
    # instead of failing. A deployment that ships a real model sets this false.
    vision_fallback_to_heuristic: bool = True
    # Verdicts below this confidence are answered with "needs manual review" and
    # a medium score rather than a guess.
    min_confidence: float = 0.35

    # --- /analyze limits --------------------------------------------------
    max_images_per_request: int = 4
    max_image_bytes: int = 8 * 1024 * 1024
    # Shared secret the API's Celery worker sends as X-Internal-Token. Empty means
    # "no check" (development only). The API reads the same AI_INTERNAL_TOKEN.
    ai_internal_token: str = ""

    # Optional LLM used only to polish text. Deterministic templates are the
    # fallback and the only path when these are empty.
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance (cached after first call)."""
    return Settings()
