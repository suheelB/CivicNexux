"""HTTP client for ``services/ai``'s ``POST /analyze``.

Everything that can go wrong is turned into one exception with a stable ``code``
and a ``retryable`` flag, so the Celery task decides *once* whether to retry or to
fall back to "medium, needs manual review":

* a timeout, a refused connection or a 5xx is retryable - the service may come back;
* a 4xx or an unparseable body is not - retrying an unreadable photo or a payload
  bug only delays the manual review.

Photos are read from object storage by this service and uploaded as multipart, so
the AI service needs no storage credentials and no network path to MinIO.
"""

from __future__ import annotations

import httpx
from pydantic import ValidationError

from app.ai.schemas import AnalyzeResponse
from app.core.config import Settings
from app.models.enums import ComplaintCategory

ANALYZE_PATH = "/analyze"
#: The AI service only accepts jpeg/png/webp; the API stores every photo as JPEG.
PHOTO_CONTENT_TYPE = "image/jpeg"


class AiServiceError(RuntimeError):
    """A failed call to the AI service.

    Attributes:
        code: Stable reason, for example ``"ai_timeout"``; stored with the
            complaint so an officer can see why a report needs manual review.
        retryable: Whether another attempt could plausibly succeed.
    """

    def __init__(self, code: str, *, retryable: bool, detail: str = "") -> None:
        """Store the code and retry policy.

        Args:
            code: Stable machine-readable reason.
            retryable: Whether the caller should try again.
            detail: Developer-facing detail, never shown to a citizen.
        """
        super().__init__(detail or code)
        self.code = code
        self.retryable = retryable


def post_analyze(
    client: httpx.Client,
    settings: Settings,
    *,
    latitude: float,
    longitude: float,
    category: ComplaintCategory,
    context: dict[str, float | int | None],
    photos: list[tuple[str, bytes]],
) -> AnalyzeResponse:
    """Send one complaint's photos and context to the AI service.

    Args:
        client: HTTP client (injected so tests can use a mock transport).
        settings: AI service URL, timeout and optional internal token.
        latitude: WGS84 latitude of the complaint.
        longitude: WGS84 longitude of the complaint.
        category: Category the citizen chose.
        context: Duplicate count, age, road class and nearest-POI distances.
        photos: ``(object key, bytes)`` pairs; the key only names the part.

    Returns:
        AnalyzeResponse: The parsed verdict.

    Raises:
        AiServiceError: The call failed, was refused, or returned an unusable body.
    """
    files = [
        ("images", (f"photo-{index}.jpg", data, PHOTO_CONTENT_TYPE))
        for index, (_key, data) in enumerate(photos)
    ]
    form = {
        "latitude": repr(latitude),
        "longitude": repr(longitude),
        "category_claimed": category.value,
        "context": _context_json(context),
    }
    headers: dict[str, str] = {}
    if settings.ai_internal_token.strip():
        headers["X-Internal-Token"] = settings.ai_internal_token

    url = f"{settings.ai_service_url.rstrip('/')}{ANALYZE_PATH}"
    try:
        response = client.post(
            url,
            files=files,
            data=form,
            headers=headers,
            timeout=settings.ai_analysis_timeout_seconds,
        )
    except httpx.TimeoutException as exc:
        raise AiServiceError("ai_timeout", retryable=True, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise AiServiceError("ai_unreachable", retryable=True, detail=str(exc)) from exc

    if response.status_code >= 500:
        raise AiServiceError(
            "ai_unavailable", retryable=True, detail=f"status {response.status_code}"
        )
    if response.status_code >= 400:
        raise AiServiceError("ai_refused", retryable=False, detail=f"status {response.status_code}")
    try:
        return AnalyzeResponse.model_validate(response.json())
    except (ValidationError, ValueError) as exc:
        raise AiServiceError("ai_bad_response", retryable=False, detail=str(exc)) from exc


def _context_json(context: dict[str, float | int | None]) -> str:
    """Serialise the context with no ``None`` values.

    The AI service's model accepts ``null`` for an unknown distance, but sending
    only the fields we actually measured keeps the request honest: an absent
    distance then takes the model's default rather than an explicit null.
    """
    import json

    return json.dumps({key: value for key, value in context.items() if value is not None})
