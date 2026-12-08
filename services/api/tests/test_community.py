"""Chunk 10: complaint timeline, upvotes, citizen reopen, wards and the near map."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.models.enums import UserRole
from app.models.user import User
from fastapi.testclient import TestClient

from tests.conftest import bearer
from tests.images import jpeg_bytes

LATITUDE = "14.46012"
LONGITUDE = "75.92034"


def submit(
    client: TestClient,
    user: User,
    *,
    category: str = "pothole",
    latitude: str = LATITUDE,
    longitude: str = LONGITUDE,
    text: str | None = None,
) -> dict[str, Any]:
    """Post one complaint and return its JSON body."""
    data: dict[str, str] = {"category": category, "latitude": latitude, "longitude": longitude}
    if text is not None:
        data["text"] = text
    response = client.post(
        "/complaints",
        data=data,
        files=[("photos", ("p.jpg", jpeg_bytes(), "image/jpeg"))],
        headers=bearer(user),
    )
    assert response.status_code == 201, response.text
    body: dict[str, object] = response.json()
    return body


def move_status(
    client: TestClient,
    staff: User,
    complaint_id: int,
    target: str,
    note: str | None = None,
    media_storage: object | None = None,
) -> None:
    """Drive a complaint through the admin status route."""
    payload: dict[str, str] = {"status": target}
    if note is not None:
        payload["note"] = note
    if target == "resolved":
        key = f"complaints/{complaint_id}/photo/after.jpg"
        payload["after_photo_key"] = key
        if media_storage is not None:
            media_storage.put(key, b"after", "image/jpeg")  # type: ignore[attr-defined]
    response = client.post(
        f"/admin/complaints/{complaint_id}/status", json=payload, headers=bearer(staff)
    )
    assert response.status_code == 200, response.text


def test_timeline_lists_the_created_event_first(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    created = submit(client, citizen)

    response = client.get(f"/complaints/{created['id']}/timeline", headers=bearer(citizen))

    assert response.status_code == 200
    body = response.json()
    assert body["complaint_id"] == created["id"]
    assert [item["event_type"] for item in body["items"]] == ["created"]
    assert body["items"][0]["to_status"] is None
    assert body["before_photo_urls"] == [f"memory://complaints/{created['id']}/photo/00.jpg"]
    assert body["after_photo_url"] is None


def test_timeline_matches_the_events_the_backend_wrote(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
    media_storage: object,
) -> None:
    created = submit(client, citizen)
    engineer = citizen_factory(role=UserRole.WARD_ENGINEER)
    move_status(client, engineer, int(created["id"]), "forwarded", note="sent to roads")
    move_status(client, engineer, int(created["id"]), "in_progress")
    move_status(client, engineer, int(created["id"]), "resolved", media_storage=media_storage)

    body = client.get(f"/complaints/{created['id']}/timeline", headers=bearer(citizen)).json()

    assert [(item["from_status"], item["to_status"]) for item in body["items"]] == [
        (None, None),
        ("submitted", "forwarded"),
        ("forwarded", "in_progress"),
        ("in_progress", "resolved"),
    ]
    assert body["items"][1]["note"] == "sent to roads"
    assert body["status"] == "resolved"
    assert body["after_photo_url"] is not None


def test_timeline_of_someone_elses_complaint_is_not_found(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
) -> None:
    created = submit(client, citizen)

    response = client.get(
        f"/complaints/{created['id']}/timeline", headers=bearer(citizen_factory())
    )

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "complaint_not_found"


def test_timeline_requires_a_token(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    created = submit(client, citizen)

    assert client.get(f"/complaints/{created['id']}/timeline").status_code == 401


def test_upvote_raises_the_affected_count_once(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
) -> None:
    created = submit(client, citizen)
    supporter = citizen_factory()

    first = client.post(f"/complaints/{created['id']}/upvote", headers=bearer(supporter))
    again = client.post(f"/complaints/{created['id']}/upvote", headers=bearer(supporter))

    assert first.status_code == 200
    assert first.json() == {
        "complaint_id": created["id"],
        "affected_count": 2,
        "counted": True,
    }
    assert again.json()["counted"] is False
    assert again.json()["affected_count"] == 2


def test_upvoting_your_own_complaint_is_refused(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    created = submit(client, citizen)

    response = client.post(f"/complaints/{created['id']}/upvote", headers=bearer(citizen))

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "own_complaint"


def test_upvote_is_rate_limited_per_hour(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
) -> None:
    supporter = citizen_factory()
    first = submit(client, citizen, latitude="14.46012")
    second = submit(client, citizen, latitude="14.46060")
    client.app_settings.upvote_max_per_hour = 1

    allowed = client.post(f"/complaints/{first['id']}/upvote", headers=bearer(supporter))
    limited = client.post(f"/complaints/{second['id']}/upvote", headers=bearer(supporter))

    assert allowed.status_code == 200
    assert limited.status_code == 429
    assert limited.json()["detail"]["code"] == "upvote_rate_limited"
    assert int(limited.headers["Retry-After"]) > 0


def test_closed_complaints_cannot_be_upvoted(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
) -> None:
    created = submit(client, citizen)
    engineer = citizen_factory(role=UserRole.WARD_ENGINEER)
    move_status(client, engineer, int(created["id"]), "forwarded")
    move_status(client, engineer, int(created["id"]), "resolved")
    move_status(client, engineer, int(created["id"]), "closed")

    response = client.post(f"/complaints/{created['id']}/upvote", headers=bearer(citizen_factory()))

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "complaint_not_open"


def test_citizen_reopens_a_resolved_complaint_with_a_reason(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
) -> None:
    created = submit(client, citizen)
    engineer = citizen_factory(role=UserRole.WARD_ENGINEER)
    move_status(client, engineer, int(created["id"]), "forwarded")
    move_status(client, engineer, int(created["id"]), "resolved")

    response = client.post(
        f"/complaints/{created['id']}/reopen",
        json={"reason": "The pit is still there after the rain"},
        headers=bearer(citizen),
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "reopened"
    timeline = client.get(f"/complaints/{created['id']}/timeline", headers=bearer(citizen)).json()
    assert timeline["items"][-1]["to_status"] == "reopened"
    assert timeline["items"][-1]["note"] == "The pit is still there after the rain"


def test_reopening_an_open_complaint_is_refused(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    created = submit(client, citizen)

    response = client.post(
        f"/complaints/{created['id']}/reopen",
        json={"reason": "Still broken"},
        headers=bearer(citizen),
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "complaint_not_resolved"


def test_reopen_rejects_a_too_short_reason(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    created = submit(client, citizen)

    response = client.post(
        f"/complaints/{created['id']}/reopen", json={"reason": "x"}, headers=bearer(citizen)
    )

    assert response.status_code == 422


def test_ward_transparency_counts_open_and_resolved(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
) -> None:
    created = submit(client, citizen)
    engineer = citizen_factory(role=UserRole.WARD_ENGINEER)
    move_status(client, engineer, int(created["id"]), "forwarded")

    open_body = client.get("/public/wards").json()
    assert open_body["items"]
    busy = open_body["items"][0]
    assert busy["open_count"] == 1
    assert busy["resolved_count"] == 0
    assert busy["avg_resolution_hours"] is None
    assert busy["code"] == "W01"

    move_status(client, engineer, int(created["id"]), "resolved")

    resolved = client.get("/public/wards").json()["items"][0]
    assert resolved["open_count"] == 0
    assert resolved["resolved_count"] == 1
    assert resolved["avg_resolution_hours"] is not None


def test_public_wards_lists_every_ward_without_a_token(
    client: TestClient, wards: dict[int, int]
) -> None:
    body = client.get("/public/wards").json()

    assert [item["code"] for item in body["items"]] == ["W01", "W02", "W03"]


def test_near_me_keeps_only_complaints_inside_the_radius(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    inside = submit(client, citizen, latitude="14.46012", longitude="75.92034")
    submit(client, citizen, category="garbage", latitude="14.47000", longitude="75.92000")

    body = client.get(
        "/public/complaints",
        params={"near_lat": 14.46012, "near_lon": 75.92034, "radius_m": 300},
    ).json()

    assert [item["id"] for item in body["items"]] == [inside["id"]]


def test_near_me_requires_all_three_parameters(client: TestClient) -> None:
    response = client.get("/public/complaints", params={"near_lat": 14.46})

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_near"


def test_open_only_hides_resolved_complaints(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
) -> None:
    kept = submit(client, citizen)
    gone = submit(client, citizen, category="garbage", latitude="14.4700", longitude="75.9200")
    engineer = citizen_factory(role=UserRole.WARD_ENGINEER)
    move_status(client, engineer, int(gone["id"]), "forwarded")
    move_status(client, engineer, int(gone["id"]), "resolved")

    items = client.get("/public/complaints", params={"open_only": "true"}).json()["items"]

    assert [item["id"] for item in items] == [kept["id"]]


def test_upvote_refuses_a_complaint_the_map_hides(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
) -> None:
    """A duplicate is never upvoted: its original already carries the count."""
    created = submit(client, citizen)
    submit(client, citizen, latitude="14.4602")
    duplicates = client.get("/complaints/mine", headers=bearer(citizen)).json()
    duplicate = next(item for item in duplicates if item["duplicate_of"] is not None)

    response = client.post(
        f"/complaints/{duplicate['id']}/upvote", headers=bearer(citizen_factory())
    )

    assert response.status_code == 404
    assert created["id"] != duplicate["id"]
