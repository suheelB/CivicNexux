"""JWT access tokens and opaque refresh tokens.

The access token is a short-lived HS256 JWT carrying the subject and role, so a
request needs no database lookup for authorisation. The refresh token is a random
opaque string whose SHA-256 is stored in ``refresh_tokens``: it must be revocable
and rotate on every use, which a self-contained JWT cannot do without a
revocation list.
"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from typing import Any

import jwt

from app.auth.clock import seconds_from_now, utcnow
from app.core.config import Settings

TOKEN_TYPE = "access"  # noqa: S105 - a claim value, not a credential


class TokenError(Exception):
    """Raised when a token is missing, malformed, expired or of the wrong type."""


@dataclass(frozen=True, slots=True)
class AccessClaims:
    """Decoded access-token claims.

    Attributes:
        user_id: ``users.id`` of the authenticated account.
        role: Role value at issue time.
        expires_at: Expiry as a UNIX timestamp.
    """

    user_id: int
    role: str
    expires_at: int


def create_access_token(user_id: int, role: str, settings: Settings) -> tuple[str, int]:
    """Create a signed access token.

    Args:
        user_id: Account the token belongs to.
        role: Role value stored in the token.
        settings: Provides the secret, algorithm, issuer and TTL.

    Returns:
        tuple[str, int]: The encoded token and its lifetime in seconds.
    """
    issued_at = utcnow()
    expires_at = int(seconds_from_now(settings.access_token_ttl_seconds).timestamp())
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "typ": TOKEN_TYPE,
        "iss": settings.jwt_issuer,
        "iat": int(issued_at.timestamp()),
        "exp": expires_at,
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, settings.access_token_ttl_seconds


def decode_access_token(token: str, settings: Settings) -> AccessClaims:
    """Verify and decode an access token.

    Args:
        token: Raw JWT from the Authorization header.
        settings: Provides the secret, algorithm and issuer.

    Returns:
        AccessClaims: The decoded claims.

    Raises:
        TokenError: The token is invalid, expired, or is not an access token.
    """
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "sub", "typ", "iss"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError("token is invalid") from exc

    if payload.get("typ") != TOKEN_TYPE:
        raise TokenError("token type is not access")

    try:
        user_id = int(str(payload["sub"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise TokenError("token subject is invalid") from exc

    return AccessClaims(
        user_id=user_id, role=str(payload.get("role", "")), expires_at=int(payload["exp"])
    )


def new_refresh_token() -> str:
    """Return a fresh opaque refresh token value."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    """Return the SHA-256 hex digest stored for a refresh token."""
    return hashlib.sha256(token.encode()).hexdigest()
