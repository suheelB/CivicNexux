"""GET /complaints/mine, GET /complaints/{id} and the anonymised public list."""

from __future__ import annotations

from collections.abc import Callable

import pytest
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
) -> dict[str, object]:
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


def test_public_list_hides_photos_text_and_owner(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    submit(client, citizen, text="My gate is blocked")

    response = client.get("/public/complaints")

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    item = items[0]
    assert set(item) == {
        "id",
        "category",
        "status",
        "severity",
        "ward",
        "latitude",
        "longitude",
        "affected_count",
        "created_at",
    }
    assert "photo" not in response.text.lower()
    assert "My gate is blocked" not in response.text
    assert "client_id" not in item


def test_public_coordinates_are_coarsened(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    submit(client, citizen)

    item = client.get("/public/complaints").json()["items"][0]

    assert item["latitude"] == pytest.approx(14.46)
    assert item["longitude"] == pytest.approx(75.92)


def test_public_list_is_anonymous(client: TestClient, citizen: User, wards: dict[int, int]) -> None:
    submit(client, citizen)

    assert client.get("/public/complaints").status_code == 200


def test_public_list_excludes_duplicates(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    submit(client, citizen)
    submit(client, citizen, latitude="14.4602")

    items = client.get("/public/complaints").json()["items"]

    assert len(items) == 1
    assert items[0]["affected_count"] == 2


def test_public_list_can_filter_by_ward_and_category(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    submit(client, citizen, category="pothole")
    submit(client, citizen, category="garbage", latitude="14.4700", longitude="75.9200")

    by_category = client.get("/public/complaints", params={"category": "garbage"}).json()
    assert [item["category"] for item in by_category["items"]] == ["garbage"]

    by_ward = client.get("/public/complaints", params={"ward": "W03"}).json()
    assert len(by_ward["items"]) == 1

    empty = client.get("/public/complaints", params={"ward": "W09"}).json()
    assert empty["items"] == []


def test_my_complaints_lists_only_my_own_newest_first(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
) -> None:
    mine = submit(client, citizen, category="pothole")
    submit(client, citizen_factory(), category="garbage", latitude="14.4700", longitude="75.9200")
    newer = submit(client, citizen, category="drainage", latitude="14.4602")

    response = client.get("/complaints/mine", headers=bearer(citizen))

    assert response.status_code == 200
    ids = [item["id"] for item in response.json()]
    assert ids == [newer["id"], mine["id"]]


def test_my_complaints_requires_a_token(client: TestClient) -> None:
    assert client.get("/complaints/mine").status_code == 401


def test_owner_can_read_a_single_complaint(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    created = submit(client, citizen)

    response = client.get(f"/complaints/{created['id']}", headers=bearer(citizen))

    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_another_citizen_gets_not_found_not_forbidden(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
) -> None:
    created = submit(client, citizen)

    response = client.get(f"/complaints/{created['id']}", headers=bearer(citizen_factory()))

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "complaint_not_found"


def test_staff_can_read_any_complaint(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
) -> None:
    created = submit(client, citizen)
    engineer = citizen_factory(role=UserRole.WARD_ENGINEER)

    response = client.get(f"/complaints/{created['id']}", headers=bearer(engineer))

    assert response.status_code == 200


def test_reading_requires_a_token(client: TestClient, citizen: User, wards: dict[int, int]) -> None:
    created = submit(client, citizen)

    assert client.get(f"/complaints/{created['id']}").status_code == 401


def test_photo_urls_are_signed_for_the_owner(
    client: TestClient, citizen: User, wards: dict[int, int]
) -> None:
    created = submit(client, citizen)

    response = client.get(f"/complaints/{created['id']}", headers=bearer(citizen))

    assert response.json()["photo_urls"] == [f"memory://complaints/{created['id']}/photo/00.jpg"]
