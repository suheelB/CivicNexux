"""Staff accounts: creation and email + password (+ optional TOTP) login.

Citizens never appear here; ``create_staff_account`` refuses the citizen role so a
mistake cannot hand a dashboard login to an ordinary account.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password, needs_rehash, verify_password
from app.auth.phones import PhoneCipher
from app.auth.totp import verify_code as verify_totp
from app.core.config import Settings
from app.models.enums import UserRole
from app.models.user import User

# Verified against when the email is unknown, so a missing account and a wrong
# password take roughly the same time.
_DUMMY_HASH = "$argon2id$v=19$m=65536,t=3,p=4$c2FsdHNhbHRzYWx0c2FsdA$8sZ0dJ0h0y1kQ0oG9y3S4g"


class StaffError(Exception):
    """Staff authentication failure with a stable machine-readable code."""

    code = "staff_error"


class EmailAlreadyUsed(StaffError):
    """Another account already owns the email address."""

    code = "email_taken"


class InvalidCredentials(StaffError):
    """The email/password pair is wrong, or the account cannot sign in."""

    code = "invalid_credentials"


class TotpRequired(StaffError):
    """The account has a second factor enabled and no code was supplied."""

    code = "totp_required"


class TotpInvalid(StaffError):
    """The supplied second-factor code is wrong."""

    code = "totp_invalid"


def normalize_email(email: str) -> str:
    """Return the lower-case, trimmed form stored in ``users.email``."""
    return email.strip().lower()


def create_staff_account(
    session: Session,
    settings: Settings,
    *,
    email: str,
    password: str,
    role: UserRole,
    display_name: str | None = None,
) -> User:
    """Create a staff account with an Argon2id password.

    Args:
        session: Open session; the caller commits.
        settings: Password policy.
        email: Login identity; stored lower-cased.
        password: Clear password, hashed before it touches the database.
        role: One of the staff roles.
        display_name: Optional human name.

    Returns:
        User: The new, flushed account.

    Raises:
        ValueError: The role is ``citizen`` (citizens use OTP, not passwords).
        EmailAlreadyUsed: The address is already registered.
    """
    if role is UserRole.CITIZEN:
        raise ValueError("citizens do not have password accounts")

    user = User(
        email=normalize_email(email),
        password_hash=hash_password(password, settings.password_min_length),
        role=role,
        display_name=display_name,
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise EmailAlreadyUsed("email is already registered") from exc
    return user


def find_staff_by_email(session: Session, email: str) -> User | None:
    """Return the account with this email, or ``None``."""
    return session.execute(
        select(User).where(User.email == normalize_email(email))
    ).scalar_one_or_none()


def authenticate_staff(
    session: Session,
    settings: Settings,
    *,
    email: str,
    password: str,
    totp_code: str | None = None,
) -> User:
    """Authenticate a staff account.

    Args:
        session: Open session; this function commits a password rehash when the
            stored parameters are outdated.
        settings: Password policy and phone-encryption key for the TOTP secret.
        email: Login email.
        password: Clear password.
        totp_code: Six-digit code when the account has a second factor.

    Returns:
        User: The authenticated account.

    Raises:
        InvalidCredentials: Unknown email, wrong password, citizen account or a
            soft-deleted account.
        TotpRequired: The account has TOTP enabled but no code was supplied.
        TotpInvalid: The supplied code does not match.
    """
    user = find_staff_by_email(session, email)

    if user is None or user.password_hash is None:
        verify_password(_DUMMY_HASH, password)
        raise InvalidCredentials("email or password is incorrect")

    if not verify_password(user.password_hash, password):
        raise InvalidCredentials("email or password is incorrect")

    if user.is_deleted or user.role is UserRole.CITIZEN:
        raise InvalidCredentials("email or password is incorrect")

    if user.totp_enabled:
        secret = _totp_secret(session, settings, user)
        if not totp_code:
            raise TotpRequired("a TOTP code is required")
        if secret is None or not verify_totp(secret, totp_code):
            raise TotpInvalid("the TOTP code is incorrect")

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password, settings.password_min_length)
        session.commit()

    return user


def _totp_secret(session: Session, settings: Settings, user: User) -> str | None:
    """Decrypt and return the account's TOTP secret, or ``None``."""
    if not user.totp_secret_encrypted:
        return None
    return PhoneCipher(settings.phone_encryption_key).decrypt(user.totp_secret_encrypted)


def start_totp_enrollment(session: Session, settings: Settings, user: User) -> tuple[str, str]:
    """Create a TOTP secret for ``user`` and return it with its provisioning URI.

    The factor is not active until the user confirms a code, so a half-finished
    enrolment cannot lock them out.

    Args:
        session: Open session; the caller commits.
        settings: Provides the encryption key for the stored secret.
        user: Staff account enrolling.

    Returns:
        tuple[str, str]: Base32 secret and ``otpauth://`` provisioning URI.
    """
    from app.auth.totp import generate_secret, provisioning_uri

    secret = generate_secret()
    user.totp_secret_encrypted = PhoneCipher(settings.phone_encryption_key).encrypt(secret)
    user.totp_enabled = False
    uri = provisioning_uri(secret, user.email or f"user-{user.id}")
    return secret, uri


def confirm_totp_enrollment(session: Session, settings: Settings, user: User, code: str) -> None:
    """Activate the second factor once the user proves they can generate a code.

    Args:
        session: Open session; the caller commits.
        settings: Provides the encryption key.
        user: Staff account confirming enrolment.
        code: Current six-digit code from the authenticator app.

    Raises:
        TotpInvalid: The code does not match the stored secret.
    """
    secret = _totp_secret(session, settings, user)
    if secret is None or not verify_totp(secret, code):
        raise TotpInvalid("the TOTP code is incorrect")
    user.totp_enabled = True
