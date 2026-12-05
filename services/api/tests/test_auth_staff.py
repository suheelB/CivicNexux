"""Staff authentication: email + Argon2 password, optional TOTP, and refusals."""

from __future__ import annotations

from typing import Any

import pyotp
import pytest
from app.auth.staff import EmailAlreadyUsed, create_staff_account
from app.models.enums import UserRole
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.conftest import otp_provider_of

EMAIL = "engineer@davanagerecity.example"
PASSWORD = "engineer-password-1"


def make_staff(client: TestClient, db_session: Session, **overrides: object) -> None:
    """Create the ward-engineer account used by most tests here."""
    settings = client.app_settings
    create_staff_account(
        db_session,
        settings,
        email=str(overrides.get("email", EMAIL)),
        password=str(overrides.get("password", PASSWORD)),
        role=UserRole(str(overrides.get("role", UserRole.WARD_ENGINEER.value))),
    )
    db_session.commit()


def staff_login(
    client: TestClient, password: str = PASSWORD, totp_code: str | None = None, email: str = EMAIL
) -> Any:
    """Post the staff login request."""
    body: dict[str, Any] = {"email": email, "password": password}
    if totp_code is not None:
        body["totp_code"] = totp_code
    return client.post("/auth/staff/login", json=body)


def test_staff_login_returns_tokens_and_role(client: TestClient, db_session: Session) -> None:
    make_staff(client, db_session)

    response = staff_login(client)

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["role"] == "ward_engineer"
    assert body["user"]["email"] == EMAIL
    assert body["tokens"]["access_token"]


def test_email_is_case_insensitive(client: TestClient, db_session: Session) -> None:
    make_staff(client, db_session)

    response = staff_login(client, email=EMAIL.upper())

    assert response.status_code == 200


def test_wrong_password_is_rejected(client: TestClient, db_session: Session) -> None:
    make_staff(client, db_session)

    response = staff_login(client, password="not-the-password")

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "invalid_credentials"


def test_unknown_email_is_rejected_with_the_same_code(client: TestClient) -> None:
    response = staff_login(client, email="nobody@davanagerecity.example")

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "invalid_credentials"


def test_citizens_cannot_get_password_accounts(db_session: Session, client: TestClient) -> None:
    settings = client.app_settings

    with pytest.raises(ValueError, match="citizens"):
        create_staff_account(
            db_session,
            settings,
            email="citizen@example.com",
            password=PASSWORD,
            role=UserRole.CITIZEN,
        )


def test_duplicate_email_is_refused(client: TestClient, db_session: Session) -> None:
    make_staff(client, db_session)
    settings = client.app_settings

    with pytest.raises(EmailAlreadyUsed):
        create_staff_account(
            db_session,
            settings,
            email=EMAIL,
            password=PASSWORD,
            role=UserRole.SANITATION_OFFICER,
        )


def test_short_password_is_refused_by_the_admin_api(
    client: TestClient, db_session: Session
) -> None:
    make_staff(client, db_session, email="admin@davanagerecity.example", role=UserRole.SUPER_ADMIN)
    login = staff_login(client, email="admin@davanagerecity.example")
    token = login.json()["tokens"]["access_token"]

    response = client.post(
        "/admin/staff",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "email": "new.officer@davanagerecity.example",
            "password": "short",
            "role": "sanitation_officer",
        },
    )

    assert response.status_code == 422


def test_totp_enrolment_then_login_requires_the_code(
    client: TestClient, db_session: Session
) -> None:
    make_staff(client, db_session)
    token = staff_login(client).json()["tokens"]["access_token"]
    auth = {"Authorization": f"Bearer {token}"}

    setup = client.post("/auth/totp/setup", headers=auth)
    assert setup.status_code == 200
    secret = setup.json()["secret"]

    confirm = client.post(
        "/auth/totp/confirm", headers=auth, json={"code": pyotp.TOTP(secret).now()}
    )
    assert confirm.status_code == 204

    without_code = staff_login(client)
    assert without_code.status_code == 401
    assert without_code.json()["detail"]["code"] == "totp_required"

    wrong_code = staff_login(client, totp_code="000000")
    assert wrong_code.status_code == 401
    assert wrong_code.json()["detail"]["code"] == "totp_invalid"

    with_code = staff_login(client, totp_code=pyotp.TOTP(secret).now())
    assert with_code.status_code == 200


def test_totp_confirm_rejects_a_wrong_code(client: TestClient, db_session: Session) -> None:
    make_staff(client, db_session)
    token = staff_login(client).json()["tokens"]["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    client.post("/auth/totp/setup", headers=auth)

    response = client.post("/auth/totp/confirm", headers=auth, json={"code": "000000"})

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "totp_invalid"


def test_citizen_cannot_start_totp_enrolment(
    client: TestClient,
) -> None:
    code = client.post("/auth/otp/request", json={"phone": "+918192123456"}).status_code
    assert code == 202
    provider = otp_provider_of(client)
    login = client.post(
        "/auth/otp/verify",
        json={
            "phone": "+918192123456",
            "code": provider.last_code(),
            "consent_version": "test-consent-v1",
        },
    )
    token = login.json()["tokens"]["access_token"]

    response = client.post("/auth/totp/setup", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403
