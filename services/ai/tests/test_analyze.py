"""``POST /analyze``: the contract the API's Celery task depends on."""

from __future__ import annotations

import json

from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from httpx import Response

from tests.images import image_bytes


def make_client(**overrides: object) -> TestClient:
    """Build a client that always uses the heuristic model."""
    values: dict[str, object] = {
        "environment": "test",
        "log_level": "WARNING",
        "app_version": "0.1.0",
        "ai_model_version": "test",
        "vision_model": "heuristic",
        "onnx_model_path": "does/not/exist.onnx",
        "min_confidence": 0.35,
        "max_images_per_request": 4,
        "max_image_bytes": 2 * 1024 * 1024,
        "ai_internal_token": "",
    }
    values.update(overrides)
    return TestClient(create_app(Settings(**values)))  # type: ignore[arg-type]


def post(
    client: TestClient,
    *,
    kind: str = "pothole",
    claimed: str = "pothole",
    context: str | None = None,
    latitude: float = 14.46,
    longitude: float = 75.92,
    headers: dict[str, str] | None = None,
    files: list[tuple[str, tuple[str, bytes, str]]] | None = None,
) -> Response:
    """Send one analysis request with a synthetic photo."""
    payload = files or [("images", ("photo.jpg", image_bytes(kind), "image/jpeg"))]
    data: dict[str, str] = {
        "latitude": str(latitude),
        "longitude": str(longitude),
        "category_claimed": claimed,
    }
    if context is not None:
        data["context"] = context
    return client.post("/analyze", files=payload, data=data, headers=headers or {})


def test_health_still_works() -> None:
    with make_client() as client:
        assert client.get("/health").status_code == 200


def test_matching_pothole_photo_gets_a_high_severity() -> None:
    with make_client() as client:
        response = post(client)

    assert response.status_code == 200
    body = response.json()
    assert body["category_detected"] == "pothole"
    assert body["category_match"] is True
    assert body["model_version"] == "heuristic-1"
    assert body["score_0_100"] >= 60
    assert body["severity_band"] in {"high", "critical"}
    assert body["confidence"] >= 0.35
    assert body["reason"].endswith(".")
    assert body["reason_kn"].endswith(".")
    assert "manual_review_required" not in body["reason_codes"]


def test_wrong_category_is_answered_not_rejected() -> None:
    with make_client() as client:
        response = post(client, kind="pothole", claimed="garbage")

    assert response.status_code == 200
    body = response.json()
    assert body["category_detected"] == "pothole"
    assert body["category_match"] is False
    assert body["reason_codes"][0] == "category_mismatch"


def test_uninformative_photo_asks_for_manual_review() -> None:
    with make_client() as client:
        response = post(client, kind="wall", claimed="pothole")

    assert response.status_code == 200
    body = response.json()
    assert body["category_match"] is False
    assert body["score_0_100"] == 50
    assert body["severity_band"] == "medium"
    assert "photo_uninformative" in body["reason_codes"]
    assert "manual_review_required" in body["reason_codes"]


def test_context_features_raise_the_score() -> None:
    context = json.dumps(
        {
            "near_school_m": 60.0,
            "duplicate_count": 3,
            "age_days": 12.0,
            "road_class": "arterial",
        }
    )
    with make_client() as client:
        plain = post(client).json()
        urgent = post(client, context=context).json()

    assert urgent["score_0_100"] > plain["score_0_100"]
    assert "near_school" in urgent["reason_codes"]
    assert urgent["components"]["proximity"] > 0


def test_second_photo_can_supply_the_more_confident_verdict() -> None:
    files = [
        ("images", ("wall.jpg", image_bytes("wall"), "image/jpeg")),
        ("images", ("pothole.jpg", image_bytes("pothole"), "image/jpeg")),
    ]
    with make_client() as client:
        body = post(client, files=files).json()

    assert body["category_detected"] == "pothole"
    assert body["category_match"] is True


def test_unreadable_photo_is_refused_with_a_code() -> None:
    files = [("images", ("photo.jpg", b"not an image", "image/jpeg"))]
    with make_client() as client:
        response = post(client, files=files)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "image_unreadable"


def test_too_many_photos_are_refused() -> None:
    files = [
        ("images", (f"p{index}.jpg", image_bytes("pothole"), "image/jpeg")) for index in range(5)
    ]
    with make_client() as client:
        response = post(client, files=files)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "too_many_images"


def test_coordinates_outside_wgs84_are_refused() -> None:
    with make_client() as client:
        response = post(client, latitude=91.0)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_coordinates"


def test_malformed_context_is_refused() -> None:
    with make_client() as client:
        broken_json = post(client, context="{oops")
        not_an_object = post(client, context="[1, 2]")
        unknown_field = post(client, context=json.dumps({"ward": 7}))

    assert broken_json.status_code == 422
    assert broken_json.json()["detail"]["code"] == "invalid_context"
    assert not_an_object.status_code == 422
    assert unknown_field.status_code == 422


def test_unknown_claimed_category_is_refused() -> None:
    with make_client() as client:
        response = post(client, claimed="vandalism")

    assert response.status_code == 422


def test_internal_token_is_enforced_when_configured() -> None:
    with make_client(ai_internal_token="shared-secret") as client:
        refused = post(client)
        allowed = post(client, headers={"X-Internal-Token": "shared-secret"})

    assert refused.status_code == 401
    assert refused.json()["detail"]["code"] == "invalid_internal_token"
    assert allowed.status_code == 200


def test_missing_model_is_a_503() -> None:
    with make_client(
        vision_model="onnx",
        onnx_model_path="does/not/exist.onnx",
        vision_fallback_to_heuristic=False,
    ) as client:
        response = post(client)

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "model_unavailable"
