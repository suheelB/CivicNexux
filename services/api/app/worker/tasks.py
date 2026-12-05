"""Celery tasks.

:func:`analyze_complaint` forwards a freshly filed complaint to the AI service.
It runs off the request path so a slow model never holds a citizen's upload open.

Persisting the AI verdict (category, 0-100 score, one-line reason, status change to
``ai_verified``) is chunk 4's job, together with the deterministic template
fallback; this task deliberately only delivers the job and reports the outcome, so
nothing here has to be undone when that lands.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import get_settings
from app.db.session import create_session_factory, get_engine
from app.models.complaint import Complaint
from app.worker.celery_app import celery_app

logger = logging.getLogger(__name__)

ANALYSIS_PATH = "/analyze"
ANALYSIS_TIMEOUT_SECONDS = 20.0


@celery_app.task(name="app.worker.tasks.analyze_complaint", bind=True, max_retries=3)
def analyze_complaint(self: Any, complaint_id: int) -> dict[str, Any]:
    """Send one complaint to the AI service for category and severity advice.

    Args:
        complaint_id: Database id of the complaint to analyse.

    Returns:
        dict: ``{"complaint_id": ..., "status": ...}`` where status is
        ``"submitted"``, ``"not_found"`` or ``"ai_unavailable"``.

    Raises:
        celery.exceptions.Retry: The AI service could not be reached; the task is
            retried with backoff instead of being dropped.
    """
    settings = get_settings()
    factory = create_session_factory(get_engine())
    with factory() as session:
        complaint = session.get(Complaint, complaint_id)
        if complaint is None:
            logger.warning("analysis asked for missing complaint %s", complaint_id)
            return {"complaint_id": complaint_id, "status": "not_found"}
        payload = {
            "complaint_id": complaint.id,
            "category": complaint.category.value,
            "ward_id": complaint.ward_id,
            "photo_keys": list(complaint.photo_urls),
            "voice_note_key": complaint.voice_note_url,
            "text": complaint.text_note,
        }

    try:
        response = httpx.post(
            f"{settings.ai_service_url.rstrip('/')}{ANALYSIS_PATH}",
            json=payload,
            timeout=ANALYSIS_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning(
            "AI analysis unavailable for complaint %s (%s); retrying",
            complaint_id,
            type(exc).__name__,
        )
        raise self.retry(exc=exc, countdown=30 * (self.request.retries + 1)) from exc

    logger.info("AI analysis accepted for complaint %s", complaint_id)
    return {"complaint_id": complaint_id, "status": "submitted"}
