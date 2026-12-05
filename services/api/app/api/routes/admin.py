"""Staff administration: the smallest endpoints the RBAC guard needs to be real.

Only a super admin creates staff accounts; the commissioner can read the list.
The first super admin is bootstrapped with ``scripts/create_staff.py`` because open
self-registration for privileged accounts would be a security hole.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.deps import DbSession, SettingsDep, require_roles
from app.api.schemas.staff import StaffCreateIn, StaffOut
from app.auth.staff import EmailAlreadyUsed, create_staff_account
from app.models.enums import UserRole
from app.models.user import User

router = APIRouter(prefix="/admin", tags=["admin"])

ReadStaff = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.COMMISSIONER))
WriteStaff = Depends(require_roles(UserRole.SUPER_ADMIN))


@router.get("/staff", response_model=list[StaffOut], dependencies=[ReadStaff])
def list_staff(session: DbSession) -> list[StaffOut]:
    """List every staff account (super admin and commissioner)."""
    users = session.execute(
        select(User).where(User.role != UserRole.CITIZEN).order_by(User.id)
    ).scalars()
    return [StaffOut.model_validate(user) for user in users]


@router.post(
    "/staff",
    response_model=StaffOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[WriteStaff],
)
def create_staff(payload: StaffCreateIn, session: DbSession, settings: SettingsDep) -> StaffOut:
    """Create an officer or administrator account (super admin only).

    Raises:
        HTTPException: 409 when the email is already registered.
    """
    try:
        user = create_staff_account(
            session,
            settings,
            email=str(payload.email),
            password=payload.password,
            role=payload.role,
            display_name=payload.display_name,
        )
    except EmailAlreadyUsed as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail={"code": exc.code}
        ) from exc

    session.commit()
    return StaffOut.model_validate(user)
