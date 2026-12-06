"""Celery application for Civic Nexus background work.

One queue, ``analysis``, carries complaint analysis jobs. The API publishes to it
by task name (``app.worker.tasks.analyze_complaint``) so the web process never has
to import the task bodies.

Run it with::

    celery -A app.worker.celery_app worker --loglevel=info --queues=analysis
"""

from __future__ import annotations

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "civic-nexus",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)
celery_app.conf.update(
    task_default_queue="analysis",
    task_track_started=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    result_expires=3600,
    broker_connection_retry_on_startup=True,
    timezone="UTC",
    enable_utc=True,
)
celery_app.autodiscover_tasks(["app.worker"])

#: Beat cadence. Both scans are idempotent, so a late or repeated tick is harmless:
#: the SLA sweep marks what it sent, and the dispatch retry only picks rows whose
#: backoff has genuinely elapsed.
_SWEEP_SECONDS = settings.sla_sweep_interval_minutes * 60
celery_app.conf.beat_schedule = {
    "sla-sweep": {
        "task": "app.worker.tasks.sla_sweep",
        "schedule": float(_SWEEP_SECONDS),
    },
    "dispatch-retry": {
        "task": "app.worker.tasks.retry_failed_dispatches",
        "schedule": float(_SWEEP_SECONDS),
    },
}
