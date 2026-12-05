"""De-duplication: same category, within 30 m and 14 days, becomes an affected count.

A duplicate is evidence, not noise: it inflates the original's ``affected_count``
and never gets its own dispatch or AI job.
"""

from __future__ import annotations

from datetime import timedelta

import httpx
import pytest
from app.auth.clock import utcnow
from app.models.complaint import Complaint
from app.models.enums import ComplaintStatus, EventType
from app.models.event import Event
from app.models.user import User
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from tests.conftest import bearer
from tests.fakes import RecordingAnalysisQueue
from tests.images import jpeg_bytes

# About 22 m north of the first point: a duplicate.
NEAR_LATITUDE = "14.4602"
# About 111 m north: a different problem on the same street.
FAR_LATITUDE = "14.4610"
LONGITUDE = "75.9200"


def submit(
    client: TestClient,
    user: User,
    *,
    latitude: str,
    category: str = "pothole",
) -> httpx.Response:
    """Post one complaint at the given latitude."""
    return client.post(
        "/complaints",
        data={"category": category, "latitude": latitude, "longitude": LONGITUDE},
        files=[("photos", ("p.jpg", jpeg_bytes(), "image/jpeg"))],
        headers=bearer(user),
    )


def test_a_nearby_same_category_report_is_linked_as_a_duplicate(
    client: TestClient,
    citizen: User,
    wards: dict[int, int],
    db_session: Session,
    analysis_queue: RecordingAnalysisQueue,
) -> None:
    original = submit(client, citizen, latitude="14.4600")
    duplicate = submit(client, citizen, latitude=NEAR_LATITUDE)

    assert original.status_code == 201
    assert duplicate.status_code == 201
    assert duplicate.json()["status"] == ComplaintStatus.DUPLICATE.value
    assert duplicate.json()["duplicate_of"] == original.json()["id"]

    stored_original = db_session.get(Complaint, original.json()["id"])
    assert stored_original is not None
    assert stored_original.affected_count == 2
    # Only the original is analysed and dispatched.
    assert analysis_queue.enqueued == [stored_original.id]


def test_the_duplicate_gets_its_own_audit_row_and_the_original_a_link_event(
    client: TestClient, citizen: User, wards: dict[int, int], db_session: Session
) -> None:
    original = submit(client, citizen, latitude="14.4600")
    duplicate = submit(client, citizen, latitude=NEAR_LATITUDE)

    events = db_session.execute(select(Event).order_by(Event.id)).scalars().all()
    assert [event.event_type for event in events] == [
        EventType.CREATED,
        EventType.CREATED,
        EventType.DUPLICATE_LINKED,
    ]
    link = events[-1]
    assert link.complaint_id == original.json()["id"]
    assert link.payload["duplicate_id"] == duplicate.json()["id"]
    assert link.payload["affected_count"] == 2


def test_each_extra_report_raises_the_affected_count(
    client: TestClient, citizen: User, wards: dict[int, int], db_session: Session
) -> None:
    original = submit(client, citizen, latitude="14.4600")
    submit(client, citizen, latitude=NEAR_LATITUDE)
    submit(client, citizen, latitude="14.4598")

    stored = db_session.get(Complaint, original.json()["id"])
    assert stored is not None
    assert stored.affected_count == 3


def test_reports_further_than_30_metres_stay_separate(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    submit(client, citizen, latitude="14.4600")
    far = submit(client, citizen, latitude=FAR_LATITUDE)

    assert far.status_code == 201
    assert far.json()["status"] == ComplaintStatus.SUBMITTED.value
    assert far.json()["duplicate_of"] is None


def test_a_different_category_at_the_same_spot_stays_separate(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    submit(client, citizen, latitude="14.4600", category="pothole")
    garbage = submit(client, citizen, latitude=NEAR_LATITUDE, category="garbage")

    assert garbage.json()["status"] == ComplaintStatus.SUBMITTED.value
    assert garbage.json()["duplicate_of"] is None


def test_reports_older_than_the_window_are_not_merged(
    client: TestClient, citizen: User, wards: dict[int, int], db_session: Session
) -> None:
    original = submit(client, citizen, latitude="14.4600")
    stored = db_session.get(Complaint, original.json()["id"])
    assert stored is not None
    stored.created_at = utcnow() - timedelta(days=15)
    db_session.flush()

    later = submit(client, citizen, latitude=NEAR_LATITUDE)

    assert later.json()["status"] == ComplaintStatus.SUBMITTED.value


def test_a_duplicate_is_not_itself_a_merge_target(
    client: TestClient, citizen: User, wards: dict[int, int], db_session: Session
) -> None:
    original = submit(client, citizen, latitude="14.4600")
    submit(client, citizen, latitude=NEAR_LATITUDE)
    third = submit(client, citizen, latitude="14.4599")

    assert third.json()["duplicate_of"] == original.json()["id"]
    stored = db_session.get(Complaint, original.json()["id"])
    assert stored is not None
    assert stored.affected_count == 3


@pytest.mark.parametrize("category", ["pothole", "garbage", "drainage"])
def test_merging_works_for_every_category(
    client: TestClient, citizen: User, wards: dict[int, int], category: str
) -> None:
    submit(client, citizen, latitude="14.4600", category=category)
    second = submit(client, citizen, latitude=NEAR_LATITUDE, category=category)

    assert second.json()["status"] == ComplaintStatus.DUPLICATE.value
