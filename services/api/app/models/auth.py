"""Authentication side tables: OTP challenges, refresh tokens and consents."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import UserRole  # noqa: F401  (imported for symmetry with other models)


class OtpChallenge(Base):
    """One one-time password issued to a phone number.

    Rows are never updated after ``consumed_at`` is set, so the table doubles as
    the rate-limiting ledger: the request limit counts rows created in the last
    hour for the same ``phone_hash``.

    Attributes:
        phone_hash: Keyed hash of the phone number the code was sent to.
        code_hash: SHA-256 of ``pepper:code``; the code itself is not stored.
        purpose: Why the code was issued (``login`` today).
        attempts: Wrong guesses so far; the challenge locks at the configured max.
        expires_at: When the code stops being valid.
        consumed_at: When it was successfully used, or locked after too many tries.
    """

    __tablename__ = "otp_challenges"
    __table_args__ = (
        Index("ix_otp_challenges_phone_hash_created_at", "phone_hash", "created_at"),
        CheckConstraint("attempts >= 0", name="attempts_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    phone_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False, server_default="login")
    attempts: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    def __repr__(self) -> str:
        """Return a debugging representation; the code and phone are not included."""
        return f"OtpChallenge(id={self.id!r}, purpose={self.purpose!r})"


class RefreshToken(Base):
    """A refresh token, stored as a hash so a database leak cannot be replayed.

    Rotation is single-use: refreshing revokes the presented row and issues a new
    one linked through ``rotated_from_id``.

    Attributes:
        user_id: Owner of the token.
        token_hash: SHA-256 of the opaque token value.
        expires_at: Absolute expiry, independent of the access token.
        revoked_at: Set on rotation, logout or account deletion.
        rotated_from_id: The token this one replaced, for lineage.
    """

    __tablename__ = "refresh_tokens"
    __table_args__ = (Index("ix_refresh_tokens_user_id_expires_at", "user_id", "expires_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rotated_from_id: Mapped[int | None] = mapped_column(
        ForeignKey("refresh_tokens.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    @property
    def is_usable(self) -> bool:
        """Whether this token is still valid and unused."""
        from app.auth.clock import utcnow

        return self.revoked_at is None and self.expires_at > utcnow()

    def __repr__(self) -> str:
        """Return a debugging representation without the token hash."""
        return f"RefreshToken(id={self.id!r}, user_id={self.user_id!r})"


class Consent(Base):
    """A record of one accepted consent text (DPDP Act: purpose and notice).

    Append-only by convention: a new consent version adds a row rather than
    editing an old one, which is what an audit needs.

    Attributes:
        user_id: Who consented.
        consent_version: Version identifier of the accepted text.
        accepted_at: When it was accepted.
        locale: Language the consent text was shown in.
    """

    __tablename__ = "consents"
    __table_args__ = (
        UniqueConstraint("user_id", "consent_version", name="uq_consents_user_id_consent_version"),
        CheckConstraint("locale IN ('en', 'kn')", name="locale_supported"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    consent_version: Mapped[str] = mapped_column(String(40), nullable=False)
    locale: Mapped[str] = mapped_column(String(5), nullable=False, server_default="en")
    accepted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    def __repr__(self) -> str:
        """Return a debugging representation."""
        return f"Consent(user_id={self.user_id!r}, version={self.consent_version!r})"
