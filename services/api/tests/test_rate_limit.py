"""OTP rate limiting: 5 requests per phone per hour, enforced in the database."""

from __future__ import annotations

from typing import Any

from app.auth.phones import hash_phone
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

PHONE = "+918192123456"
OTHER_PHONE = "+918192999999"


def request_otp(client: TestClient, phone: str = PHONE) -> Any:
    """Ask for a code."""
    return client.post("/auth/otp/request", json={"phone": phone})


def test_sixth_request_in_the_hour_is_rate_limited(client: TestClient) -> None:
    for attempt in range(5):
        assert request_otp(client).status_code == 202, f"request {attempt + 1} should pass"

    sixth = request_otp(client)

    assert sixth.status_code == 429
    assert sixth.json()["detail"]["code"] == "otp_rate_limited"
    assert sixth.headers["Retry-After"]
    retry_after = sixth.json()["detail"]["retry_after_seconds"]
    assert 0 < retry_after <= 3600


def test_a_different_phone_is_not_affected(client: TestClient) -> None:
    for _ in range(5):
        assert request_otp(client).status_code == 202

    assert request_otp(client, OTHER_PHONE).status_code == 202


def test_requests_older_than_an_hour_do_not_count(client: TestClient, db_session: Session) -> None:
    settings = client.app_settings
    phone_hash = hash_phone(PHONE, settings.phone_hash_pepper)
    db_session.execute(
        text(
            "INSERT INTO otp_challenges (phone_hash, code_hash, expires_at, created_at) "
            "VALUES (:phone_hash, :code_hash, now() - interval '2 hours', "
            "now() - interval '2 hours')"
        ),
        {"phone_hash": phone_hash, "code_hash": "0" * 64},
    )
    db_session.flush()

    for _ in range(5):
        assert request_otp(client).status_code == 202


def test_rate_limit_is_per_phone_not_global(client: TestClient) -> None:
    for _ in range(5):
        assert request_otp(client).status_code == 202

    assert request_otp(client, OTHER_PHONE).status_code == 202
    assert request_otp(client).status_code == 429
