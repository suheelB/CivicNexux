"""Request and response bodies for staff administration."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import UserRole


class StaffCreateIn(BaseModel):
    """Create an officer or administrator account."""

    email: EmailStr
    password: str = Field(min_length=10, max_length=200)
    role: UserRole
    display_name: str | None = Field(default=None, max_length=120)

    @field_validator("role")
    @classmethod
    def _staff_only(cls, value: UserRole) -> UserRole:
        """Refuse ``citizen``: citizens log in with an OTP, not a password."""
        if value is UserRole.CITIZEN:
            raise ValueError("citizens cannot have password accounts")
        return value


class StaffOut(BaseModel):
    """A staff account as the dashboard sees it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str | None
    role: UserRole
    display_name: str | None = None
    totp_enabled: bool = False
    created_at: datetime
