"""Handing a new complaint to the AI worker.

Celery is the transport, but the API only needs one verb - "analyse this complaint
later" - so the route depends on :class:`AnalysisQueue`, not on Celery. Tests
inject a recorder, which keeps the suite free of a broker and makes "was exactly
one job queued?" a one-line assertion.

A broker outage must not lose a complaint the citizen just filed: the row is
already written, so a failed enqueue is logged and the complaint stays
``submitted`` until the AI pass picks it up.
"""

from __future__ import annotations

import logging
from typing import Protocol

logger = logging.getLogger(__name__)

ANALYSIS_TASK_NAME = "app.worker.tasks.analyze_complaint"


class AnalysisQueue(Protocol):
    """A queue that can accept one complaint for analysis."""

    def enqueue(self, complaint_id: int) -> None:
        """Schedule analysis of ``complaint_id``; must not block for long."""
        ...


class CeleryAnalysisQueue:
    """Publish analysis jobs to the Celery broker (Redis)."""

    def __init__(self, broker_url: str, result_backend: str) -> None:
        """Remember where the broker lives; the client is created on first use.

        Args:
            broker_url: Celery broker, for example ``redis://redis:6379/1``.
            result_backend: Celery result backend.
        """
        self._broker_url = broker_url
        self._result_backend = result_backend
        self._client: object | None = None

    def _celery(self) -> object:
        """Return the Celery application used only for publishing.

        Returns:
            object: A ``celery.Celery`` instance configured from settings.
        """
        if self._client is None:
            from celery import Celery

            client = Celery("civic-nexus-api", broker=self._broker_url)
            client.conf.result_backend = self._result_backend
            client.conf.task_default_queue = "analysis"
            self._client = client
        return self._client

    def enqueue(self, complaint_id: int) -> None:
        """Publish ``analyze_complaint`` for one complaint.

        Args:
            complaint_id: Database id of the new complaint.
        """
        from celery import Celery
        from kombu.exceptions import KombuError

        client = self._celery()
        assert isinstance(client, Celery)  # narrowing for mypy
        try:
            client.send_task(ANALYSIS_TASK_NAME, args=[complaint_id], queue="analysis")
        except (KombuError, OSError) as exc:
            logger.warning(
                "could not queue AI analysis for complaint %s: %s",
                complaint_id,
                type(exc).__name__,
            )
