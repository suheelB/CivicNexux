"""Application settings.

All configuration arrives through environment variables (see ``.env.example`` at
the repository root). Nothing secret is committed; the defaults here are safe
local-development placeholders only and must be overridden outside local dev.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

API_SERVICE_NAME = "civic-nexus-api"


class Settings(BaseSettings):
    """Runtime configuration for the HTTP API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    environment: str = "development"
    log_level: str = "INFO"
    app_version: str = "0.1.0"
    service_name: str = API_SERVICE_NAME

    # Comma-separated list of browser origins allowed to call the API.
    api_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = "postgresql+psycopg://civic:civic_local_dev@localhost:5432/civic_nexus"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    s3_endpoint_url: str = "http://localhost:9000"
    s3_bucket_media: str = "civic-nexus-media"
    s3_access_key: str = "civic_minio"
    s3_secret_key: str = "civic_minio_local_dev"
    s3_region: str = "us-east-1"
    s3_use_ssl: bool = False
    # Host the *client* can reach, used only to rewrite signed URLs. Inside the
    # compose network the store is ``minio:9000``; a phone or browser needs
    # ``http://localhost:9000``. Empty means "sign for the API's own endpoint".
    s3_public_endpoint_url: str = ""

    # Pepper used to hash phone numbers. Never log or return this value.
    phone_hash_pepper: str = "civic_local_dev_change_me"

    # Key used to encrypt the phone number copy kept for notifications. Any
    # string works: it is stretched into a Fernet key. Production must set it.
    phone_encryption_key: str = "civic_local_dev_change_me_phone_key"

    # --- Auth -------------------------------------------------------------
    jwt_secret: str = "civic_local_dev_change_me_jwt"
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "civic-nexus-api"
    access_token_ttl_seconds: int = 900
    refresh_token_ttl_seconds: int = 2_592_000  # 30 days

    # OTP: 6 digits, 5 minutes, 5 requests per phone per hour, 5 attempts each.
    otp_ttl_seconds: int = 300
    otp_length: int = 6
    otp_max_requests_per_hour: int = 5
    otp_max_attempts: int = 5
    otp_provider: str = "console"  # console | mock

    # Version of the consent text citizens accept. Bump when the text changes.
    consent_version: str = "2026-12-dpdp-v1"
    password_min_length: int = 10

    # --- Community (chunk 10) ---------------------------------------------
    # "I have this problem too" clicks one citizen may make in an hour. The limit
    # exists so one supporter cannot inflate a pile (or the affected count).
    upvote_max_per_hour: int = 10

    ai_service_url: str = "http://localhost:8100"
    # --- AI analysis (chunk 5) --------------------------------------------
    # How long one /analyze call may take before the task backs off and retries.
    ai_analysis_timeout_seconds: float = 20.0
    # Photos sent to the AI service per complaint. The AI accepts at most four.
    ai_max_images: int = 3
    # Shared secret sent as X-Internal-Token. Empty means "no check" (development).
    # A deployment must set the same value on the AI service and on this worker.
    ai_internal_token: str = ""

    # --- Complaint letter (chunk 4) ---------------------------------------
    # An optional LLM may only rephrase the deterministic letter. It is off by
    # default: with the flag false, or the endpoint or key empty, no request leaves
    # the API and the templates are sent as written. The validator in
    # ``app.complaint_text.validator`` rejects any rewrite that drops a fact.
    llm_polish_enabled: bool = False
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 8.0

    # --- Routing, dispatch and SLA (chunk 6) ------------------------------
    # Email leaves through SMTP when ``smtp_host`` is set; otherwise the console
    # channel logs one line per message and counts as delivered, which is what dev
    # and the tests use. Nothing is ever sent to a citizen's inbox.
    email_provider: str = "console"  # console | smtp
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "complaints@davanagerecity.example"
    smtp_use_tls: bool = True
    smtp_timeout_seconds: float = 10.0

    # WhatsApp has no contracted provider yet, so dev and CI use the mock channel.
    # ``http`` posts the bilingual message as JSON to ``whatsapp_api_url``.
    whatsapp_provider: str = "mock"  # mock | http
    whatsapp_api_url: str = ""
    whatsapp_api_token: str = ""
    whatsapp_timeout_seconds: float = 10.0

    # Retry policy for a failed send: 60 s, 120 s, 240 s, ... capped at an hour.
    dispatch_max_attempts: int = 5
    dispatch_backoff_base_seconds: int = 60
    dispatch_backoff_cap_seconds: int = 3600
    # Queue the dispatch as soon as the AI pass stores its verdict.
    auto_dispatch_after_analysis: bool = True

    # SLA defaults, used when no ``sla_rules`` row matches. They mirror the seeded
    # rows: Critical 24 h, High 72 h, Medium 7 d, Low 14 d.
    sla_hours_critical: int = 24
    sla_hours_high: int = 72
    sla_hours_medium: int = 168
    sla_hours_low: int = 336
    # Warn when this fraction of the window has elapsed (0.75 = 75%).
    sla_warning_fraction: float = 0.75
    # Celery beat cadence for the SLA sweep and the dispatch retry scan.
    sla_sweep_interval_minutes: int = 15

    # --- Citizen notifications (chunk 7) ----------------------------------
    # Push goes through FCM. ``mock`` logs a masked token and counts as delivered,
    # which is what dev and CI use; ``fcm`` posts to the legacy HTTP endpoint, which
    # needs FCM_SERVER_KEY. The HTTP v1 API needs an OAuth2 service account and is
    # deliberately not implemented yet.
    notifications_enabled: bool = True
    push_provider: str = "mock"  # mock | fcm
    fcm_endpoint: str = "https://fcm.googleapis.com/fcm/send"
    fcm_server_key: str = ""
    push_timeout_seconds: float = 10.0

    # SMS is the fallback when push cannot be delivered. ``console`` logs a masked
    # number; ``http`` POSTs {to, body} to SMS_API_URL.
    sms_provider: str = "console"  # console | http
    sms_api_url: str = ""
    sms_api_token: str = ""
    sms_timeout_seconds: float = 10.0

    # --- Complaints -------------------------------------------------------
    # Uploads: 1-3 photos per complaint, 8 MB each before processing, stored at
    # most 1600 px on the long edge as a quality-82 JPEG.
    max_photos_per_complaint: int = 3
    max_photo_bytes: int = 8 * 1024 * 1024
    max_photo_edge: int = 1600
    photo_jpeg_quality: int = 82
    max_voice_note_bytes: int = 5 * 1024 * 1024
    # A report of the same category within this radius and window is merged into
    # the original as a duplicate instead of opening a second ticket.
    duplicate_radius_m: int = 30
    duplicate_window_days: int = 14

    @property
    def cors_origin_list(self) -> list[str]:
        """Return the allowed CORS origins as a clean list."""
        return [origin.strip() for origin in self.api_cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance (cached after first call)."""
    return Settings()
