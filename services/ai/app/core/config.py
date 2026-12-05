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

    # Vision model (ONNX). Absent is fine in chunk 0; inference reports
    # "unavailable" instead of crashing once the endpoint exists.
    onnx_model_path: str = "/models/vision.onnx"
    ai_model_version: str = "unversioned"

    # Optional LLM used only to polish text. Deterministic templates are the
    # fallback and the only path when these are empty.
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance (cached after first call)."""
    return Settings()
