"""Login sessions: issue, rotate and revoke refresh tokens.

One refresh token is one session. Rotation marks the presented row revoked and
links the new row to it, so a stolen token that is replayed after the legitimate
client refreshed it is rejected.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth.clock import seconds_from_now, utcnow
from app.auth.tokens import create_access_token, hash_refresh_token, new_refresh_token
from app.core.config import Settings
from app.models.auth import RefreshToken
from app.models.user import User


class RefreshRejected(Exception):
    """The refresh token is unknown, revoked or expired."""


@dataclass(frozen=True, slots=True)
class TokenPair:
    """A freshly issued access/refresh pair.

    Attributes:
        access_token: Short-lived JWT for the Authorization header.
        expires_in: Access-token lifetime in seconds.
        refresh_token: Opaque value to store client-side and rotate on use.
        refresh_expires_in: Refresh-token lifetime in seconds.
    """

    access_token: str
    expires_in: int
    refresh_token: str
    refresh_expires_in: int


def issue_token_pair(
    session: Session, settings: Settings, user: User, rotated_from_id: int | None = None
) -> TokenPair:
    """Create a session for ``user``.

    Args:
        session: Open session; the caller commits.
        settings: Token lifetimes and signing secret.
        user: Account the tokens belong to.
        rotated_from_id: Row this token replaces, when rotating.

    Returns:
        TokenPair: The new tokens.
    """
    refresh_value = new_refresh_token()
    session.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(refresh_value),
            expires_at=seconds_from_now(settings.refresh_token_ttl_seconds),
            rotated_from_id=rotated_from_id,
        )
    )
    access_token, expires_in = create_access_token(user.id, user.role.value, settings)
    return TokenPair(
        access_token=access_token,
        expires_in=expires_in,
        refresh_token=refresh_value,
        refresh_expires_in=settings.refresh_token_ttl_seconds,
    )


def rotate_refresh_token(
    session: Session, settings: Settings, presented_token: str
) -> tuple[User, TokenPair]:
    """Revoke ``presented_token`` and issue its replacement.

    Args:
        session: Open session; this function commits.
        settings: Token lifetimes and signing secret.
        presented_token: The refresh token the client sent.

    Returns:
        tuple[User, TokenPair]: Owner and the new token pair.

    Raises:
        RefreshRejected: The token is unknown, already used, expired, or belongs
            to a deleted account.
    """
    row = session.execute(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(presented_token))
    ).scalar_one_or_none()

    if row is None or not row.is_usable:
        raise RefreshRejected("refresh token is not usable")

    user = session.get(User, row.user_id)
    if user is None or user.is_deleted:
        raise RefreshRejected("refresh token is not usable")

    row.revoked_at = utcnow()
    pair = issue_token_pair(session, settings, user, rotated_from_id=row.id)
    session.commit()
    return user, pair


def revoke_refresh_token(session: Session, presented_token: str) -> None:
    """Revoke one refresh token if it exists. Idempotent."""
    session.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(presented_token))
        .where(RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )


def revoke_all_for_user(session: Session, user_id: int) -> int:
    """Revoke every active refresh token of an account; returns rows affected."""
    result = session.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id)
        .where(RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    return int(getattr(result, "rowcount", 0) or 0)
