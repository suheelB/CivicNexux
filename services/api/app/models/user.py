"""Citizens and staff accounts.

Privacy, in one place:

- The phone number is stored as ``phone_hash`` (keyed SHA-256, used to find the
  account again) plus ``phone_encrypted`` (Fernet ciphertext, only decrypted when
  a notification has to be addressed). The clear number is never logged.
- Staff authenticate with email + Argon2id password; citizens never have a
  password at all.
- ``DELETE /me`` sets ``deleted_at`` and scrubs the identifying columns; the row
  stays so complaint history and the append-only audit remain valid.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.db.types import enum_column
from app.models.enums import UserRole


class User(Base, TimestampMixin):
    """An account: a citizen found by phone hash, or staff found by email.

    Attributes:
        phone_hash: Keyed SHA-256 of the E.164 phone number; ``None`` for staff
            accounts that never had one.
        phone_encrypted: Reversible ciphertext of the phone number, for
            notifications only. ``None`` once the account is deleted.
        email: Staff login identity, lower-cased. ``None`` for citizens.
        password_hash: Argon2id hash. ``None`` for citizens.
        totp_secret_encrypted: Base32 TOTP secret, encrypted at rest.
        totp_enabled: Whether the second factor is required at login.
        role: Citizen or one of the staff roles.
        locale: Preferred language, ``en`` or ``kn``.
        consent_given_at: When the DPDP consent screen was last accepted.
        consent_version: Version of the consent text accepted.
        deleted_at: Set when the citizen asked for erasure.
    """

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "phone_hash IS NULL OR length(phone_hash) = 64", name="phone_hash_is_sha256"
        ),
        CheckConstraint("locale IN ('en', 'kn')", name="locale_supported"),
        CheckConstraint("phone_hash IS NOT NULL OR email IS NOT NULL", name="identity_present"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    phone_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    phone_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    email: Mapped[str | None] = mapped_column(Text, nullable=True, unique=True)
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    totp_secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    totp_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    display_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    role: Mapped[UserRole] = mapped_column(
        enum_column(UserRole, "user_role"), nullable=False, server_default=UserRole.CITIZEN.value
    )
    locale: Mapped[str] = mapped_column(String(5), nullable=False, server_default="en")
    consent_given_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    consent_version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def is_deleted(self) -> bool:
        """Whether the account has been erased at the citizen's request."""
        return self.deleted_at is not None

    @property
    def is_staff(self) -> bool:
        """Whether this account acts for the corporation rather than as a citizen."""
        return self.role is not UserRole.CITIZEN

    def __repr__(self) -> str:
        """Return a debugging representation. Never includes phone hash or email."""
        return f"User(id={self.id!r}, role={self.role!r})"
