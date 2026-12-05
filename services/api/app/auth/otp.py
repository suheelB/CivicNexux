"""Issue and verify one-time passwords, with the 5-per-hour rate limit.

Rate limiting is a count over ``otp_challenges`` rather than a Redis counter: the
ledger already exists, it survives an API restart, and it works with several API
processes. Redis can replace it later without changing the API contract.

Codes are stored as ``sha256(pepper:code)``. With six digits the search space is
small, so the protection is the short TTL plus the attempt limit, not the hash.
"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.clock import seconds_from_now, utcnow
from app.auth.phones import hash_phone
from app.auth.providers import OtpProvider
from app.core.config import Settings
from app.models.auth import OtpChallenge

RATE_WINDOW_SECONDS = 3600


class OtpError(Exception):
    """Base class for OTP failures carrying a stable machine-readable code."""

    code = "otp_error"

    def __init__(self, message: str = "") -> None:
        """Create the error with an optional human-readable message."""
        super().__init__(message or self.code)


class OtpRateLimited(OtpError):
    """Too many codes requested for this phone within the rate window."""

    code = "otp_rate_limited"

    def __init__(self, retry_after_seconds: int) -> None:
        """Store how long the caller should wait."""
        super().__init__("too many OTP requests")
        self.retry_after_seconds = retry_after_seconds


class OtpRejected(OtpError):
    """The code was wrong, expired, already used, or the challenge is locked.

    The specific reason (``otp_invalid``, ``otp_expired``, ``otp_locked``) is the
    instance's ``code``, so the API can return it verbatim.
    """

    code = "otp_invalid"

    def __init__(self, code: str) -> None:
        """Store the specific rejection code."""
        super().__init__(code)
        self.code = code


class OtpDeliveryFailed(OtpError):
    """The provider could not deliver the code."""

    code = "otp_delivery_failed"


@dataclass(frozen=True, slots=True)
class OtpGrant:
    """Result of issuing a code.

    Attributes:
        expires_in_seconds: How long the code stays valid.
        resend_after_seconds: When the caller may ask for another code.
    """

    expires_in_seconds: int
    resend_after_seconds: int


def _hash_code(settings: Settings, code: str) -> str:
    """Return the stored hash of an OTP code."""
    return hashlib.sha256(f"{settings.phone_hash_pepper}:{code}".encode()).hexdigest()


def _generate_code(length: int) -> str:
    """Return a cryptographically random numeric code of ``length`` digits."""
    upper_bound = 10**length
    return str(secrets.randbelow(upper_bound)).zfill(length)


def issue_code(
    session: Session,
    settings: Settings,
    provider: OtpProvider,
    phone: str,
    locale: str = "en",
) -> OtpGrant:
    """Create and deliver a login code for ``phone``.

    Args:
        session: Open session; this function commits.
        settings: OTP policy (TTL, length, limits) and the hashing pepper.
        provider: Delivery channel (console in development, recorder in tests).
        phone: E.164 phone number.
        locale: ``en`` or ``kn``, for the message language.

    Returns:
        OtpGrant: Validity window for the caller's response.

    Raises:
        OtpRateLimited: The phone already requested the maximum codes this hour.
        OtpDeliveryFailed: The provider raised while sending.
    """
    phone_hash = hash_phone(phone, settings.phone_hash_pepper)
    window_start = utcnow().timestamp() - RATE_WINDOW_SECONDS

    request_times: list[datetime] = list(
        session.execute(
            select(OtpChallenge.created_at)
            .where(OtpChallenge.phone_hash == phone_hash)
            .where(func.extract("epoch", OtpChallenge.created_at) >= window_start)
            .order_by(OtpChallenge.created_at)
        ).scalars()
    )
    if len(request_times) >= settings.otp_max_requests_per_hour:
        oldest = request_times[0].timestamp()
        retry_after = max(1, int(oldest + RATE_WINDOW_SECONDS - utcnow().timestamp()))
        raise OtpRateLimited(retry_after_seconds=retry_after)

    code = _generate_code(settings.otp_length)
    challenge = OtpChallenge(
        phone_hash=phone_hash,
        code_hash=_hash_code(settings, code),
        purpose="login",
        expires_at=seconds_from_now(settings.otp_ttl_seconds),
    )
    session.add(challenge)
    session.flush()

    try:
        provider.send_code(phone, code, locale)
    except Exception as exc:  # noqa: BLE001 - any provider failure is a 503-style error
        session.rollback()
        raise OtpDeliveryFailed(str(exc)) from exc

    session.commit()
    return OtpGrant(
        expires_in_seconds=settings.otp_ttl_seconds,
        resend_after_seconds=0,
    )


def verify_code(session: Session, settings: Settings, phone: str, code: str) -> None:
    """Consume the latest challenge for ``phone`` if ``code`` matches.

    Args:
        session: Open session; this function commits attempt counters and the
            consumption itself, so a failed attempt is not lost to a rollback.
        settings: OTP policy and hashing pepper.
        phone: E.164 phone number.
        code: The code the caller supplied.

    Raises:
        OtpRejected: With ``code`` set to ``otp_invalid``, ``otp_expired`` or
            ``otp_locked``.
    """
    phone_hash = hash_phone(phone, settings.phone_hash_pepper)
    challenge = session.execute(
        select(OtpChallenge)
        .where(OtpChallenge.phone_hash == phone_hash)
        # id breaks ties: two codes issued in the same second would otherwise be
        # returned in an arbitrary order and an old, used code could win.
        .order_by(OtpChallenge.created_at.desc(), OtpChallenge.id.desc())
        .limit(1)
    ).scalar_one_or_none()

    if challenge is None:
        raise OtpRejected("otp_invalid")

    # A consumed challenge is either already used (replay) or locked out; say which.
    if challenge.consumed_at is not None:
        raise OtpRejected(
            "otp_locked" if challenge.attempts >= settings.otp_max_attempts else "otp_invalid"
        )

    if challenge.expires_at <= utcnow():
        raise OtpRejected("otp_expired")

    if challenge.attempts >= settings.otp_max_attempts:
        raise OtpRejected("otp_locked")

    if not secrets.compare_digest(challenge.code_hash, _hash_code(settings, code)):
        challenge.attempts += 1
        if challenge.attempts >= settings.otp_max_attempts:
            challenge.consumed_at = utcnow()
        try:
            session.commit()
        except SQLAlchemyError:  # pragma: no cover - defensive
            session.rollback()
        raise OtpRejected("otp_locked" if challenge.consumed_at else "otp_invalid")

    challenge.consumed_at = utcnow()
    session.commit()
