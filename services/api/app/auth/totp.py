"""Optional TOTP second factor for staff accounts.

Staff can enable an authenticator app; when ``totp_enabled`` is set, login
requires the current six-digit code. The secret is stored encrypted with the same
key as the phone copy.
"""

from __future__ import annotations

import pyotp


def generate_secret() -> str:
    """Return a new base32 TOTP secret."""
    return pyotp.random_base32()


def provisioning_uri(secret: str, account_email: str, issuer: str = "Civic Nexus") -> str:
    """Return the ``otpauth://`` URI an authenticator app scans.

    Args:
        secret: Base32 secret.
        account_email: Label shown in the app.
        issuer: Issuer shown in the app.

    Returns:
        str: Provisioning URI.
    """
    return pyotp.TOTP(secret).provisioning_uri(name=account_email, issuer_name=issuer)


def verify_code(secret: str, code: str, valid_window: int = 1) -> bool:
    """Return whether ``code`` is valid for ``secret``.

    Args:
        secret: Base32 secret.
        code: Six-digit code from the authenticator app.
        valid_window: Number of 30-second steps tolerated either side.

    Returns:
        bool: ``True`` when the code matches.
    """
    if not code or not code.isdigit():
        return False
    return pyotp.TOTP(secret).verify(code, valid_window=valid_window)
