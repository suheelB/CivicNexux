"""client_id makes a retried submission a replay, not a second complaint.

Mobile clients retry on a flaky connection; the citizen must not end up with two
tickets, two photo uploads and two AI jobs for one pothole.
"""

from __future__ import annotations

from collections.abc import Callable

import httpx
from app.models.complaint import Complaint
from app.models.event import Event
from app.models.user import User
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tests.conftest import bearer
from tests.fakes import RecordingAnalysisQueue, RecordingMediaStorage
from tests.images import jpeg_bytes

LATITUDE = "14.4600"
LONGITUDE = "75.9200"


def submit(client: TestClient, user: User, client_id: str | None) -> httpx.Response:
    """Post one complaint, optionally carrying an idempotency key."""
    data: dict[str, str] = {
        "category": "pothole",
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
    }
    if client_id is not None:
        data["client_id"] = client_id
    return client.post(
        "/complaints",
        data=data,
        files=[("photos", ("p.jpg", jpeg_bytes(), "image/jpeg"))],
        headers=bearer(user),
    )


def count_complaints(session: Session) -> int:
    """Return how many complaint rows exist."""
    return session.execute(select(func.count()).select_from(Complaint)).scalar_one()


def test_repeating_a_client_id_returns_the_first_complaint(
    client: TestClient,
    citizen: User,
    wards: dict[int, int],
    db_session: Session,
    media_storage: RecordingMediaStorage,
    analysis_queue: RecordingAnalysisQueue,
) -> None:
    first = submit(client, citizen, "retry-key-1")
    second = submit(client, citizen, "retry-key-1")

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert count_complaints(db_session) == 1
    # Nothing was uploaded twice, and exactly one AI job exists.
    assert len(media_storage.objects) == 1
    assert analysis_queue.enqueued == [first.json()["id"]]


def test_a_replay_adds_no_second_audit_row(
    client: TestClient, citizen: User, wards: dict[int, int], db_session: Session
) -> None:
    submit(client, citizen, "audit-key")
    submit(client, citizen, "audit-key")

    events = db_session.execute(select(Event)).scalars().all()
    assert len(events) == 1


def test_different_citizens_may_reuse_the_same_client_id(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
    db_session: Session,
) -> None:
    other = citizen_factory()

    first = submit(client, citizen, "shared-key")
    second = submit(client, other, "shared-key")

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["id"] != first.json()["id"]
    assert count_complaints(db_session) == 2


def test_without_a_client_id_every_submission_is_a_new_complaint(
    client: TestClient, citizen: User, wards: dict[int, int], db_session: Session
) -> None:
    first = submit(client, citizen, None)
    second = submit(client, citizen, None)

    assert first.json()["id"] != second.json()["id"]
    assert count_complaints(db_session) == 2
