"""Staff password hashing with Argon2id.

Citizens never have a password: they log in with an OTP. Only staff accounts
(ward engineer and above) carry an Argon2id hash.
"""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

# Argon2id with the library defaults (RFC 9106 low-memory profile). Bumping the
# parameters later is safe: old hashes still verify and can be rehashed on login.
_hasher = PasswordHasher()


class WeakPasswordError(ValueError):
    """Raised when a password does not meet the minimum policy."""


def hash_password(plain: str, min_length: int = 10) -> str:
    """Return an Argon2id hash for ``plain``.

    Args:
        plain: Chosen password.
        min_length: Minimum length enforced here as well as in the API schema.

    Returns:
        str: Encoded Argon2id hash, safe to store.

    Raises:
        WeakPasswordError: The password is shorter than ``min_length``.
    """
    if len(plain) < min_length:
        raise WeakPasswordError(f"password must be at least {min_length} characters")
    return _hasher.hash(plain)


def verify_password(password_hash: str, plain: str) -> bool:
    """Return whether ``plain`` matches ``password_hash``.

    Never raises: a malformed hash or a mismatch is simply ``False``.
    """
    try:
        return _hasher.verify(password_hash, plain)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """Return whether the stored hash should be upgraded to current parameters."""
    try:
        return _hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True
