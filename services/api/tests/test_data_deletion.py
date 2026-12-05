"""DPDP data deletion: DELETE /me anonymises the account and revokes sessions."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.conftest import otp_provider_of

PHONE = "+918192123456"
CONSENT = "test-consent-v1"


def login(client: TestClient) -> dict[str, str]:
    """Complete the OTP flow and return the token pair."""
    client.post("/auth/otp/request", json={"phone": PHONE})
    provider = otp_provider_of(client)
    response = client.post(
        "/auth/otp/verify",
        json={"phone": PHONE, "code": provider.last_code(), "consent_version": CONSENT},
    )
    assert response.status_code == 200
    tokens: dict[str, str] = response.json()["tokens"]
    return tokens


def test_delete_me_scrubs_the_account(client: TestClient, db_session: Session) -> None:
    tokens = login(client)
    auth = {"Authorization": f"Bearer {tokens['access_token']}"}

    response = client.delete("/me", headers=auth)

    assert response.status_code == 204

    row = db_session.execute(
        text(
            "SELECT phone_hash, phone_encrypted, email, password_hash, display_name, "
            "deleted_at, consent_version FROM users"
        )
    ).one()
    assert row.phone_hash is not None
    assert len(row.phone_hash) == 64
    assert row.phone_encrypted is None
    assert row.email is None
    assert row.password_hash is None
    assert row.display_name is None
    assert row.deleted_at is not None
    assert row.consent_version is None


def test_tokens_stop_working_after_deletion(client: TestClient) -> None:
    tokens = login(client)
    auth = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert client.delete("/me", headers=auth).status_code == 204

    assert client.get("/me", headers=auth).status_code == 401

    refreshed = client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 401
    assert refreshed.json()["detail"]["code"] == "refresh_invalid"


def test_deleting_twice_with_the_same_token_is_401(client: TestClient) -> None:
    tokens = login(client)
    auth = {"Authorization": f"Bearer {tokens['access_token']}"}

    assert client.delete("/me", headers=auth).status_code == 204
    assert client.delete("/me", headers=auth).status_code == 401


def test_login_after_deletion_creates_a_new_account(client: TestClient) -> None:
    first = login(client)
    first_id = client.get(
        "/me", headers={"Authorization": f"Bearer {first['access_token']}"}
    ).json()["id"]
    client.delete("/me", headers={"Authorization": f"Bearer {first['access_token']}"})

    second = login(client)
    second_id = client.get(
        "/me", headers={"Authorization": f"Bearer {second['access_token']}"}
    ).json()["id"]

    assert second_id != first_id


def test_deleted_account_frees_the_phone_for_a_new_consent(client: TestClient) -> None:
    tokens = login(client)
    client.delete("/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})

    client.post("/auth/otp/request", json={"phone": PHONE})
    provider = otp_provider_of(client)
    without_consent = client.post(
        "/auth/otp/verify", json={"phone": PHONE, "code": provider.last_code()}
    )

    assert without_consent.status_code == 400
    assert without_consent.json()["detail"]["code"] == "consent_required"
