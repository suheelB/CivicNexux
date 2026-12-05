"""RBAC: the dependency guard on `/admin/*`, plus token rejection paths."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from app.api.deps import require_roles
from app.auth.phones import hash_phone
from app.auth.tokens import create_access_token
from app.core.config import Settings
from app.models.enums import UserRole
from app.models.user import User
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def make_user(session: Session, settings: Settings, role: UserRole, email: str) -> User:
    """Insert an account with the given role."""
    user = User(
        phone_hash=hash_phone(f"+9181921{role.value[:4]:0<4}", settings.phone_hash_pepper),
        email=email,
        password_hash="unused-in-this-test",
        role=role,
    )
    session.add(user)
    session.flush()
    return user


def bearer(settings: Settings, user: User) -> dict[str, str]:
    """Return an Authorization header for ``user``."""
    token, _ = create_access_token(user.id, user.role.value, settings)
    return {"Authorization": f"Bearer {token}"}


def test_admin_staff_requires_authentication(client: TestClient) -> None:
    response = client.get("/admin/staff")

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "not_authenticated"


def test_garbage_token_is_rejected(client: TestClient) -> None:
    response = client.get("/admin/staff", headers={"Authorization": "Bearer not-a-jwt"})

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "token_invalid"


def test_expired_token_is_rejected(client: TestClient, db_session: Session) -> None:
    settings = client.app_settings
    user = make_user(db_session, settings, UserRole.SUPER_ADMIN, "expired@example.com")
    expired_settings = settings.model_copy(update={"access_token_ttl_seconds": -1})
    token, _ = create_access_token(user.id, user.role.value, expired_settings)

    response = client.get("/admin/staff", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "token_invalid"


@pytest.mark.parametrize(
    "role",
    [
        UserRole.CITIZEN,
        UserRole.WARD_ENGINEER,
        UserRole.SANITATION_OFFICER,
        UserRole.DRAINAGE_OFFICER,
    ],
)
def test_roles_without_access_get_403(
    client: TestClient, db_session: Session, role: UserRole
) -> None:
    settings = client.app_settings
    user = make_user(db_session, settings, role, f"{role.value}@example.com")

    response = client.get("/admin/staff", headers=bearer(settings, user))

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "role_forbidden"
    assert "super_admin" in response.json()["detail"]["required_roles"]


def test_commissioner_can_read_staff(client: TestClient, db_session: Session) -> None:
    settings = client.app_settings
    user = make_user(db_session, settings, UserRole.COMMISSIONER, "commissioner@example.com")

    response = client.get("/admin/staff", headers=bearer(settings, user))

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_only_super_admin_can_create_staff(client: TestClient, db_session: Session) -> None:
    settings = client.app_settings
    commissioner = make_user(db_session, settings, UserRole.COMMISSIONER, "c2@example.com")
    admin = make_user(db_session, settings, UserRole.SUPER_ADMIN, "admin@example.com")
    payload = {
        "email": "new-engineer@davanagerecity.example",
        "password": "a-long-password-1",
        "role": "ward_engineer",
    }

    denied = client.post("/admin/staff", headers=bearer(settings, commissioner), json=payload)
    created = client.post("/admin/staff", headers=bearer(settings, admin), json=payload)

    assert denied.status_code == 403
    assert created.status_code == 201
    assert created.json()["role"] == "ward_engineer"


def test_citizen_cannot_be_created_as_staff(client: TestClient, db_session: Session) -> None:
    settings = client.app_settings
    admin = make_user(db_session, settings, UserRole.SUPER_ADMIN, "admin2@example.com")

    response = client.post(
        "/admin/staff",
        headers=bearer(settings, admin),
        json={"email": "nope@example.com", "password": "a-long-password-1", "role": "citizen"},
    )

    assert response.status_code == 422


def test_guard_factory_returns_a_callable() -> None:
    guard: Callable[..., User] = require_roles(UserRole.SUPER_ADMIN)

    assert callable(guard)
