"""Citizen OTP login: request, verify, consent, expiry, invalid and locked codes."""

from __future__ import annotations

from typing import Any

from app.auth.clock import seconds_from_now
from app.auth.providers import RecordingOtpProvider
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.conftest import otp_provider_of

PHONE = "+918192123456"
CONSENT = "test-consent-v1"


def request_code(client: TestClient, phone: str = PHONE) -> str:
    """Ask for a code and return what the provider recorded."""
    response = client.post("/auth/otp/request", json={"phone": phone})
    assert response.status_code == 202
    provider: RecordingOtpProvider = otp_provider_of(client)
    return provider.last_code()


def verify(client: TestClient, code: str, consent: str | None = None) -> dict[str, Any]:
    """Post the verify request and return the parsed JSON."""
    body: dict[str, Any] = {"phone": PHONE, "code": code}
    if consent is not None:
        body["consent_version"] = consent
    response = client.post("/auth/otp/verify", json=body)
    return {"status_code": response.status_code, "json": response.json(), "text": response.text}


def test_request_otp_returns_202_and_never_the_code(client: TestClient) -> None:
    response = client.post("/auth/otp/request", json={"phone": PHONE})

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "sent"
    assert body["expires_in_seconds"] == 300

    provider: RecordingOtpProvider = otp_provider_of(client)
    code = provider.last_code()
    assert code not in response.text
    assert PHONE not in response.text


def test_verify_creates_the_citizen_and_returns_tokens(client: TestClient) -> None:
    code = request_code(client)

    result = verify(client, code, consent=CONSENT)

    assert result["status_code"] == 200
    payload: Any = result["json"]
    assert isinstance(payload, dict)
    assert payload["user"]["role"] == "citizen"
    assert payload["user"]["consent_version"] == CONSENT
    assert payload["tokens"]["access_token"]
    assert payload["tokens"]["refresh_token"]
    assert PHONE not in result["text"]


def test_consent_is_required_on_first_login(client: TestClient) -> None:
    code = request_code(client)

    result = verify(client, code)

    assert result["status_code"] == 400
    assert result["json"]["detail"]["code"] == "consent_required"
    assert result["json"]["detail"]["version"] == CONSENT


def test_wrong_consent_version_is_refused(client: TestClient) -> None:
    code = request_code(client)

    result = verify(client, code, consent="some-older-notice")

    assert result["status_code"] == 400
    assert result["json"]["detail"]["code"] == "consent_required"


def test_second_login_does_not_ask_for_consent_again(client: TestClient) -> None:
    first = verify(client, request_code(client), consent=CONSENT)
    assert first["status_code"] == 200

    second = verify(client, request_code(client))

    assert second["status_code"] == 200
    assert second["json"]["user"]["id"] == first["json"]["user"]["id"]


def test_wrong_code_is_rejected_but_the_right_one_still_works(client: TestClient) -> None:
    code = request_code(client)
    wrong = "000000" if code != "000000" else "111111"

    bad = verify(client, wrong, consent=CONSENT)
    good = verify(client, code, consent=CONSENT)

    assert bad["status_code"] == 400
    assert bad["json"]["detail"]["code"] == "otp_invalid"
    assert good["status_code"] == 200


def test_expired_code_is_rejected(
    client: TestClient, db_session: Session, otp_provider: RecordingOtpProvider
) -> None:
    code = request_code(client)
    db_session.execute(
        text("UPDATE otp_challenges SET expires_at = :past"),
        {"past": seconds_from_now(-1)},
    )
    db_session.flush()

    result = verify(client, code, consent=CONSENT)

    assert result["status_code"] == 400
    assert result["json"]["detail"]["code"] == "otp_expired"


def test_challenge_locks_after_the_attempt_limit(client: TestClient) -> None:
    code = request_code(client)
    wrong = "000000" if code != "000000" else "111111"

    codes = [verify(client, wrong, consent=CONSENT)["json"]["detail"]["code"] for _ in range(5)]

    assert codes == ["otp_invalid"] * 4 + ["otp_locked"]

    blocked = verify(client, code, consent=CONSENT)
    assert blocked["status_code"] == 400
    assert blocked["json"]["detail"]["code"] == "otp_locked"


def test_code_cannot_be_replayed(client: TestClient) -> None:
    code = request_code(client)
    assert verify(client, code, consent=CONSENT)["status_code"] == 200

    replay = verify(client, code, consent=CONSENT)

    assert replay["status_code"] == 400
    assert replay["json"]["detail"]["code"] == "otp_invalid"


def test_unknown_phone_hash_is_not_storeable_as_clear_text(
    client: TestClient, db_session: Session
) -> None:
    request_code(client)

    stored = db_session.execute(text("SELECT phone_hash, phone_encrypted FROM users")).all()

    assert stored == []  # the challenge has no user yet, and no clear phone anywhere
    challenge = db_session.execute(text("SELECT phone_hash, code_hash FROM otp_challenges")).one()
    assert challenge.phone_hash != PHONE
    assert challenge.code_hash != PHONE


def test_refresh_rotates_and_revokes_the_old_token(client: TestClient) -> None:
    login = verify(client, request_code(client), consent=CONSENT)
    refresh_token = login["json"]["tokens"]["refresh_token"]

    rotated = client.post("/auth/refresh", json={"refresh_token": refresh_token})

    assert rotated.status_code == 200
    assert rotated.json()["refresh_token"] != refresh_token

    replay = client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert replay.status_code == 401
    assert replay.json()["detail"]["code"] == "refresh_invalid"


def test_logout_revokes_the_refresh_token(client: TestClient) -> None:
    login = verify(client, request_code(client), consent=CONSENT)
    refresh_token = login["json"]["tokens"]["refresh_token"]

    assert client.post("/auth/logout", json={"refresh_token": refresh_token}).status_code == 204

    assert client.post("/auth/refresh", json={"refresh_token": refresh_token}).status_code == 401


def test_me_returns_the_caller(client: TestClient) -> None:
    login = verify(client, request_code(client), consent=CONSENT)
    token = login["json"]["tokens"]["access_token"]

    response = client.get("/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["role"] == "citizen"
    assert "phone" not in response.text


def test_invalid_phone_format_is_a_422(client: TestClient) -> None:
    response = client.post("/auth/otp/request", json={"phone": "12345"})

    assert response.status_code == 422
