"""Phone number handling: normalise, hash, and encrypt for notifications.

Three different representations, each for one job:

- **E.164 text** (``+918192123456``) exists only in memory and in the encryption
  call, never in the database.
- **phone_hash** is a keyed SHA-256, which is what the database indexes: it finds
  an existing account without being reversible.
- **phone_encrypted** is Fernet ciphertext, decrypted only when a notification
  has to be addressed to the number.

Error messages never repeat the number that was rejected.
"""

from __future__ import annotations

import base64
import hashlib
import re

from cryptography.fernet import Fernet, InvalidToken

_E164 = re.compile(r"^\+[1-9][0-9]{7,14}$")
_SEPARATORS = re.compile(r"[\s()\-.]")


def normalize_phone(raw: str, default_country_code: str = "+91") -> str:
    """Return the number in E.164 form.

    Accepts ``+91 81921 23456``, ``08192123456``, ``8192123456`` (with the
    default country code) and ``0091...``.

    Args:
        raw: User-supplied phone number.
        default_country_code: Prefix applied to national numbers.

    Returns:
        str: E.164 number, for example ``+918192123456``.

    Raises:
        ValueError: The input cannot be a phone number. The message never
            contains the rejected value.
    """
    cleaned = _SEPARATORS.sub("", (raw or "")).strip()
    if not cleaned:
        raise ValueError("phone number is empty")

    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    if not cleaned.startswith("+"):
        digits = cleaned.lstrip("0")
        cleaned = f"{default_country_code}{digits}"

    if not _E164.match(cleaned):
        raise ValueError("phone number must be a valid E.164 number")
    return cleaned


def mask_phone(phone: str) -> str:
    """Return a log-safe label for a phone number, keeping only the last two digits."""
    digits = re.sub(r"[^0-9]", "", phone)
    return f"***{digits[-2:]}" if digits else "***"


def hash_phone(phone: str, pepper: str) -> str:
    """Return the keyed SHA-256 hex digest stored in ``users.phone_hash``.

    Args:
        phone: E.164 number.
        pepper: Server-side secret (``PHONE_HASH_PEPPER``).

    Returns:
        str: 64 hex characters.
    """
    return hashlib.sha256(f"{pepper}:{phone}".encode()).hexdigest()


def _fernet_key(secret: str) -> bytes:
    """Stretch an arbitrary passphrase into a valid Fernet key."""
    return base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest())


class PhoneCipher:
    """Encrypt and decrypt the phone copy kept for notifications."""

    def __init__(self, secret: str) -> None:
        """Create a cipher from ``PHONE_ENCRYPTION_KEY``.

        Args:
            secret: Any non-empty passphrase; it is stretched to a Fernet key.
        """
        if not secret:
            raise ValueError("phone encryption key must not be empty")
        self._fernet = Fernet(_fernet_key(secret))

    def encrypt(self, phone: str) -> str:
        """Return the ciphertext for an E.164 phone number."""
        return self._fernet.encrypt(phone.encode()).decode()

    def decrypt(self, ciphertext: str) -> str | None:
        """Return the phone number, or ``None`` when the ciphertext is unusable.

        A key rotation leaves old rows undecryptable; that must not crash a
        notification job, so a failure is reported as ``None``.
        """
        try:
            return self._fernet.decrypt(ciphertext.encode()).decode()
        except (InvalidToken, ValueError):
            return None
