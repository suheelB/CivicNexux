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
from app.dispatch.channels import channels_from_settings
from app.dispatch.service import dispatch_complaint as dispatch_complaint_service
from app.dispatch.service import retry_due_dispatches
from app.models.complaint import Complaint
from app.sla.service import run_sla_sweep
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

    # A verified complaint is dispatched straight away. A broker hiccup here must
    # not fail the analysis: the complaint keeps its severity, and the beat's retry
    # scan plus the demo scripts can dispatch it later.
    if outcome.result == "analysed" and settings.auto_dispatch_after_analysis:
        try:
            celery_app.send_task("app.worker.tasks.dispatch_complaint", args=[complaint_id])
        except Exception as exc:  # noqa: BLE001 - the queue is best effort
            logger.warning(
                "could not queue dispatch for complaint %s: %s",
                complaint_id,
                type(exc).__name__,
            )

    return {
        "complaint_id": complaint_id,
        "result": outcome.result,
        "detail": outcome.detail,
    }


@celery_app.task(name="app.worker.tasks.dispatch_complaint")
def dispatch_complaint(complaint_id: int) -> dict[str, Any]:
    """Route one complaint to its department and send the bilingual message.

    Failures are recorded on the complaint (event plus failed ``dispatch_log`` rows
    with ``next_attempt_at``), so this task returns instead of retrying itself; the
    periodic scan owns the backoff.

    Args:
        complaint_id: Database id of the complaint to dispatch.

    Returns:
        dict: ``{complaint_id, result, department_id, sla_due_at}``.
    """
    settings = get_settings()
    session_factory = create_session_factory(get_engine())
    with session_factory() as session:
        complaint = session.get(Complaint, complaint_id)
        if complaint is None:
            return {"complaint_id": complaint_id, "result": "missing"}
        outcome = dispatch_complaint_service(
            session, settings, complaint, channels_from_settings(settings)
        )
    return {
        "complaint_id": complaint_id,
        "result": outcome.reason,
        "department_id": outcome.department_id,
        "sla_due_at": outcome.sla_due_at.isoformat() if outcome.sla_due_at else None,
    }


@celery_app.task(name="app.worker.tasks.retry_failed_dispatches")
def retry_failed_dispatches() -> dict[str, Any]:
    """Retry every dispatch whose backoff has elapsed (beat, every 15 minutes).

    Returns:
        dict: How many complaints were retried and how many then went out.
    """
    settings = get_settings()
    session_factory = create_session_factory(get_engine())
    with session_factory() as session:
        outcomes = retry_due_dispatches(session, settings, lambda: channels_from_settings(settings))
    return {
        "retried": len(outcomes),
        "sent": sum(1 for outcome in outcomes if outcome.dispatched),
    }


@celery_app.task(name="app.worker.tasks.sla_sweep")
def sla_sweep() -> dict[str, Any]:
    """Warn at 75% of an SLA window and escalate breaches (beat, every 15 minutes).

    Returns:
        dict: Checked, warned, escalated and failed counts.
    """
    settings = get_settings()
    session_factory = create_session_factory(get_engine())
    with session_factory() as session:
        result = run_sla_sweep(session, settings, channels_from_settings(settings))
    return {
        "checked": result.checked,
        "warned": result.warnings,
        "escalated": result.escalations,
        "failed": result.failures,
    }
