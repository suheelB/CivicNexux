"""Celery tasks.

:func:`analyze_complaint` is the AI pass. It runs off the request path so a slow
model never holds a citizen's upload open, and it is a thin wrapper: the work
lives in :func:`app.ai.analysis.analyse_complaint`, which is testable without a
broker.

Retry policy:

* a timeout, a refused connection or a 5xx retries with backoff (3 attempts,
  30 s, 60 s, 90 s);
* once the attempts are spent the complaint is stored as **medium, needs manual
  review** and the task returns ``fallback`` - it never leaves a complaint without
  a severity;
* a 4xx or an unreadable photo does not retry: the same request would fail again.

A duplicate never reaches this task; intake does not queue one.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.ai.analysis import analyse_complaint
from app.complaints.storage import S3MediaStorage
from app.core.config import get_settings
from app.db.session import create_session_factory, get_engine
from app.worker.celery_app import celery_app

logger = logging.getLogger(__name__)

RETRY_BACKOFF_SECONDS = 30


@celery_app.task(name="app.worker.tasks.analyze_complaint", bind=True, max_retries=3)
def analyze_complaint(self: Any, complaint_id: int) -> dict[str, Any]:
    """Analyse one complaint and store the verdict.

    Args:
        complaint_id: Database id of the complaint to analyse.

    Returns:
        dict: ``{"complaint_id": ..., "result": ..., "detail": ...}`` where result
        is ``analysed``, ``fallback``, ``skipped`` or ``missing``.

    Raises:
        celery.exceptions.Retry: The AI service could not be reached and another
            attempt is allowed.
    """
    settings = get_settings()
    storage = S3MediaStorage(settings)
    session_factory = create_session_factory(get_engine())
    retries_left = max(0, int(self.max_retries) - int(self.request.retries))

    with httpx.Client() as client, session_factory() as session:
        outcome = analyse_complaint(
            session,
            storage,
            settings,
            complaint_id,
            client,
            retries_left=retries_left,
        )

    if outcome.result == "retry":
        countdown = RETRY_BACKOFF_SECONDS * (int(self.request.retries) + 1)
        raise self.retry(countdown=countdown)

    return {
        "complaint_id": complaint_id,
        "result": outcome.result,
        "detail": outcome.detail,
    }
