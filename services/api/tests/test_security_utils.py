"""Unit tests for the security primitives: phones, passwords, tokens, TOTP."""

from __future__ import annotations

import jwt
import pyotp
import pytest
from app.auth import totp
from app.auth.passwords import hash_password, needs_rehash, verify_password
from app.auth.phones import PhoneCipher, hash_phone, mask_phone, normalize_phone
from app.auth.tokens import TokenError, create_access_token, decode_access_token
from app.core.config import Settings

from tests.conftest import api_test_settings

PEAKER = "test-only-pepper"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("+91 81921 23456", "+918192123456"),
        ("8192123456", "+918192123456"),
        ("08192123456", "+918192123456"),
        ("0091-81921-23456", "+918192123456"),
        ("(081921) 23456", "+918192123456"),
    ],
)
def test_phone_numbers_normalise_to_e164(raw: str, expected: str) -> None:
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize("raw", ["", "   ", "abc", "+0", "12345"])
def test_impossible_phone_numbers_are_rejected(raw: str) -> None:
    with pytest.raises(ValueError, match="phone number"):
        normalize_phone(raw)


def test_error_message_never_repeats_the_number() -> None:
    with pytest.raises(ValueError) as excinfo:
        normalize_phone("12345")
    assert "12345" not in str(excinfo.value)


def test_phone_hash_is_stable_and_peppered() -> None:
    first = hash_phone("+918192123456", PEAKER)
    second = hash_phone("+918192123456", PEAKER)
    other_pepper = hash_phone("+918192123456", "another-pepper")

    assert first == second
    assert len(first) == 64
    assert first != other_pepper


def test_mask_phone_keeps_only_two_digits() -> None:
    assert mask_phone("+918192123456") == "***56"


def test_phone_cipher_round_trip() -> None:
    cipher = PhoneCipher("test-key")

    ciphertext = cipher.encrypt("+918192123456")

    assert ciphertext != "+918192123456"
    assert cipher.decrypt(ciphertext) == "+918192123456"


def test_phone_cipher_returns_none_for_other_key() -> None:
    ciphertext = PhoneCipher("test-key").encrypt("+918192123456")

    assert PhoneCipher("a-different-key").decrypt(ciphertext) is None


def test_password_hash_verifies_and_rejects() -> None:
    hashed = hash_password("correct horse battery")

    assert verify_password(hashed, "correct horse battery") is True
    assert verify_password(hashed, "wrong password") is False
    assert verify_password("not-a-hash", "correct horse battery") is False


def test_short_password_is_refused() -> None:
    with pytest.raises(ValueError, match="at least 10 characters"):
        hash_password("short", min_length=10)


def test_current_parameters_do_not_need_a_rehash() -> None:
    assert needs_rehash(hash_password("correct horse battery")) is False


def test_access_token_round_trip() -> None:
    settings = api_test_settings()

    token, expires_in = create_access_token(42, "citizen", settings)
    claims = decode_access_token(token, settings)

    assert claims.user_id == 42
    assert claims.role == "citizen"
    assert expires_in == settings.access_token_ttl_seconds


def test_expired_access_token_is_rejected() -> None:
    settings = api_test_settings().model_copy(update={"access_token_ttl_seconds": -1})
    token, _ = create_access_token(42, "citizen", settings)

    with pytest.raises(TokenError, match="expired"):
        decode_access_token(token, settings)


def test_token_signed_with_another_secret_is_rejected() -> None:
    settings = api_test_settings()
    token, _ = create_access_token(
        42,
        "citizen",
        settings.model_copy(update={"jwt_secret": "another-secret-long-enough-to-sign-with"}),
    )

    with pytest.raises(TokenError, match="invalid"):
        decode_access_token(token, settings)


def test_token_without_expected_claims_is_rejected() -> None:
    settings = api_test_settings()
    forged = jwt.encode({"sub": "1"}, settings.jwt_secret, algorithm=settings.jwt_algorithm)

    with pytest.raises(TokenError):
        decode_access_token(forged, settings)


def test_totp_code_is_accepted_once_generated() -> None:
    secret = totp.generate_secret()

    assert totp.verify_code(secret, pyotp.TOTP(secret).now()) is True
    assert totp.verify_code(secret, "000000") is False
    assert totp.verify_code(secret, "abcdef") is False


def test_totp_provisioning_uri_carries_the_issuer() -> None:
    uri = totp.provisioning_uri(totp.generate_secret(), "officer@example.com")

    assert uri.startswith("otpauth://totp/")
    assert "Civic%20Nexus" in uri or "Civic+Nexus" in uri


def test_settings_defaults_are_not_production_secrets() -> None:
    """A committed default must announce itself, not look like a real secret."""
    defaults = Settings(_env_file=None)  # type: ignore[call-arg]

    assert "change_me" in defaults.jwt_secret
    assert "change_me" in defaults.phone_hash_pepper
