"""Request and response bodies for authentication routes.

Phone numbers are normalised on the way in (``+91 81921 23456`` becomes
``+918192123456``) and never appear in a response.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.auth.phones import normalize_phone
from app.models.enums import UserRole

Locale = Literal["en", "kn"]


class OtpRequestIn(BaseModel):
    """Ask for a login code."""

    phone: str = Field(min_length=8, max_length=20)
    locale: Locale = "en"

    @field_validator("phone")
    @classmethod
    def _normalize(cls, value: str) -> str:
        """Normalise to E.164, rejecting impossible numbers with 422."""
        try:
            return normalize_phone(value)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc


class OtpRequestOut(BaseModel):
    """Confirmation that a code was sent, without ever returning the code."""

    status: Literal["sent"] = "sent"
    expires_in_seconds: int
    resend_after_seconds: int


class OtpVerifyIn(BaseModel):
    """Exchange a code for tokens, accepting the consent text on first login."""

    phone: str = Field(min_length=8, max_length=20)
    code: str = Field(min_length=4, max_length=8, pattern=r"^[0-9]+$")
    consent_version: str | None = Field(default=None, max_length=40)
    locale: Locale = "en"

    @field_validator("phone")
    @classmethod
    def _normalize(cls, value: str) -> str:
        """Normalise to E.164."""
        try:
            return normalize_phone(value)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc


class UserOut(BaseModel):
    """The caller's own account. Never includes the phone number or its hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    role: UserRole
    locale: str
    display_name: str | None = None
    email: str | None = None
    consent_version: str | None = None
    totp_enabled: bool = False
    created_at: datetime


class TokenPairOut(BaseModel):
    """An access/refresh token pair."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    refresh_token: str
    refresh_expires_in: int


class AuthResultOut(BaseModel):
    """What a successful login returns."""

    user: UserOut
    tokens: TokenPairOut


class RefreshIn(BaseModel):
    """Rotate a refresh token."""

    refresh_token: str = Field(min_length=20, max_length=200)


class StaffLoginIn(BaseModel):
    """Email + password (+ TOTP when enrolled)."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=200)
    totp_code: str | None = Field(default=None, min_length=6, max_length=6)


class TotpSetupOut(BaseModel):
    """Enrolment material for an authenticator app."""

    secret: str
    provisioning_uri: str


class TotpConfirmIn(BaseModel):
    """Prove the authenticator app works before the factor is enforced."""

    code: str = Field(min_length=6, max_length=6, pattern=r"^[0-9]+$")
