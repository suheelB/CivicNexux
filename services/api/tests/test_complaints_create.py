"""POST /complaints: geofence, photo handling, audit trail and the AI job."""

from __future__ import annotations

from io import BytesIO

import httpx
import pytest
from app.models.complaint import Complaint
from app.models.enums import ComplaintCategory, ComplaintStatus, EventType
from app.models.event import Event
from app.models.user import User
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tests.conftest import bearer
from tests.fakes import RecordingAnalysisQueue, RecordingMediaStorage
from tests.images import audio_bytes, jpeg_bytes, oversized_bytes

# Inside sample ward 1 (see infra/data/davanagere_wards.geojson).
LATITUDE = "14.4600"
LONGITUDE = "75.9200"


def post_complaint(
    client: TestClient,
    user: User,
    *,
    photos: int = 1,
    photo_bytes: list[bytes] | None = None,
    voice: bool = False,
    category: str = "pothole",
    latitude: str = LATITUDE,
    longitude: str = LONGITUDE,
    **fields: str,
) -> httpx.Response:
    """Post a complaint as ``user`` and return the response."""
    payloads = photo_bytes if photo_bytes is not None else [jpeg_bytes() for _ in range(photos)]
    files: list[tuple[str, tuple[str, bytes, str]]] = [
        ("photos", (f"photo-{index}.jpg", data, "image/jpeg"))
        for index, data in enumerate(payloads)
    ]
    if voice:
        files.append(("voice_note", ("note.ogg", audio_bytes(), "audio/ogg")))
    data = {"category": category, "latitude": latitude, "longitude": longitude, **fields}
    return client.post("/complaints", data=data, files=files, headers=bearer(user))


def count_complaints(session: Session) -> int:
    """Return how many complaint rows exist."""
    return session.execute(select(func.count()).select_from(Complaint)).scalar_one()


def test_creates_a_complaint_with_ward_photos_and_an_audit_event(
    client: TestClient,
    citizen: User,
    wards: dict[int, int],
    db_session: Session,
    media_storage: RecordingMediaStorage,
    analysis_queue: RecordingAnalysisQueue,
) -> None:
    response = post_complaint(
        client,
        citizen,
        photos=2,
        client_id="client-1",
        accuracy_m="8.5",
        text="Deep pothole near the school gate",
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == ComplaintStatus.SUBMITTED.value
    assert body["category"] == ComplaintCategory.POTHOLE.value
    assert body["ward"]["ward_number"] == 1
    assert body["ward"]["id"] == wards[1]
    assert body["latitude"] == pytest.approx(14.46)
    assert body["longitude"] == pytest.approx(75.92)
    assert body["accuracy_m"] == pytest.approx(8.5)
    assert body["client_id"] == "client-1"
    assert body["text_note"] == "Deep pothole near the school gate"
    assert body["affected_count"] == 1
    assert len(body["photo_urls"]) == 2
    assert media_storage.keys() == [
        f"complaints/{body['id']}/photo/00.jpg",
        f"complaints/{body['id']}/photo/01.jpg",
    ]

    events = db_session.execute(select(Event)).scalars().all()
    assert [event.event_type for event in events] == [EventType.CREATED]
    assert events[0].actor_role is citizen.role
    assert events[0].payload["photo_count"] == 2

    assert analysis_queue.enqueued == [body["id"]]


def test_complaint_outside_davanagere_is_rejected_in_both_languages(
    client: TestClient,
    citizen: User,
    wards: dict[int, int],
    db_session: Session,
    media_storage: RecordingMediaStorage,
    analysis_queue: RecordingAnalysisQueue,
) -> None:
    response = post_complaint(client, citizen, latitude="12.9716", longitude="77.5946")

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "outside_service_area"
    assert "Davanagere" in detail["message"]["en"]
    assert "ದಾವಣಗೆರೆ" in detail["message"]["kn"]
    assert count_complaints(db_session) == 0
    assert media_storage.objects == {}
    assert analysis_queue.enqueued == []


def test_a_complaint_needs_a_photo(
    client: TestClient, citizen: User, wards: dict[int, int], db_session: Session
) -> None:
    response = client.post(
        "/complaints",
        data={"category": "garbage", "latitude": LATITUDE, "longitude": LONGITUDE},
        headers=bearer(citizen),
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "photos_required"
    assert count_complaints(db_session) == 0


def test_four_photos_are_refused(
    client: TestClient, citizen: User, wards: dict[int, int], db_session: Session
) -> None:
    response = post_complaint(client, citizen, photos=4)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "too_many_photos"
    assert count_complaints(db_session) == 0


def test_oversized_photo_is_refused_with_413(
    client: TestClient,
    citizen: User,
    wards: dict[int, int],
    db_session: Session,
    media_storage: RecordingMediaStorage,
) -> None:
    response = post_complaint(client, citizen, photo_bytes=[oversized_bytes(8 * 1024 * 1024)])

    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "photo_too_large"
    assert count_complaints(db_session) == 0
    assert media_storage.objects == {}


def test_unreadable_photo_is_refused(
    client: TestClient, citizen: User, wards: dict[int, int], db_session: Session
) -> None:
    response = post_complaint(client, citizen, photo_bytes=[b"definitely not a jpeg"])

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "photo_unreadable"
    assert count_complaints(db_session) == 0


def test_photo_gps_is_stored_in_the_database_not_in_the_file(
    client: TestClient,
    citizen: User,
    wards: dict[int, int],
    db_session: Session,
    media_storage: RecordingMediaStorage,
) -> None:
    photo = jpeg_bytes(gps=(14.46, 75.92), make="Pixel 7")
    response = post_complaint(client, citizen, photo_bytes=[photo])

    assert response.status_code == 201
    complaint = db_session.get(Complaint, response.json()["id"])
    assert complaint is not None
    assert complaint.photo_meta[0]["gps"] == [14.46, 75.92]

    stored_key = complaint.photo_urls[0]
    stored = Image.open(BytesIO(media_storage.objects[stored_key][0]))
    assert dict(stored.getexif()) == {}


def test_voice_note_is_stored_alongside_the_photos(
    client: TestClient,
    citizen: User,
    wards: dict[int, int],
    db_session: Session,
    media_storage: RecordingMediaStorage,
) -> None:
    response = post_complaint(client, citizen, voice=True)

    assert response.status_code == 201
    complaint = db_session.get(Complaint, response.json()["id"])
    assert complaint is not None
    assert complaint.voice_note_url == f"complaints/{complaint.id}/voice.ogg"
    assert media_storage.objects[complaint.voice_note_url][1] == "audio/ogg"


def test_submitting_requires_authentication(client: TestClient) -> None:
    response = client.post(
        "/complaints",
        data={"category": "garbage", "latitude": LATITUDE, "longitude": LONGITUDE},
        files=[("photos", ("p.jpg", jpeg_bytes(), "image/jpeg"))],
    )

    assert response.status_code == 401


def test_blank_text_and_client_id_are_stored_as_null(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    response = post_complaint(client, citizen, client_id="   ", text="   ")

    assert response.status_code == 201
    assert response.json()["client_id"] is None
    assert response.json()["text_note"] is None
