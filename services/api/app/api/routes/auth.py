"""Authentication routes: citizen OTP, staff password login, tokens, deletion.

Response bodies never contain the phone number, its hash or an OTP code. Errors use
``{"code": "..."}`` so the Flutter app can translate them into en/kn strings
instead of showing server English.
"""

from __future__ import annotations

import hashlib
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.api.deps import (
    CurrentUser,
    DbSession,
    OtpProviderDep,
    SettingsDep,
    require_staff,
)
from app.api.schemas.auth import (
    AuthResultOut,
    OtpRequestIn,
    OtpRequestOut,
    OtpVerifyIn,
    RefreshIn,
    StaffLoginIn,
    TokenPairOut,
    TotpConfirmIn,
    TotpSetupOut,
    UserOut,
)
from app.auth.clock import utcnow
from app.auth.otp import OtpDeliveryFailed, OtpRateLimited, OtpRejected, issue_code, verify_code
from app.auth.phones import PhoneCipher, hash_phone
from app.auth.sessions import (
    RefreshRejected,
    TokenPair,
    issue_token_pair,
    revoke_all_for_user,
    revoke_refresh_token,
    rotate_refresh_token,
)
from app.auth.staff import (
    InvalidCredentials,
    TotpInvalid,
    TotpRequired,
    authenticate_staff,
    confirm_totp_enrollment,
    start_totp_enrollment,
)
from app.models.auth import Consent
from app.models.enums import UserRole
from app.models.user import User

router = APIRouter(prefix="/auth", tags=["auth"])
me_router = APIRouter(tags=["account"])

StaffUser = Depends(require_staff())


def _token_pair_out(pair: TokenPair) -> TokenPairOut:
    """Convert the service dataclass into the response model."""
    return TokenPairOut(
        access_token=pair.access_token,
        expires_in=pair.expires_in,
        refresh_token=pair.refresh_token,
        refresh_expires_in=pair.refresh_expires_in,
    )


@router.post("/otp/request", response_model=OtpRequestOut, status_code=status.HTTP_202_ACCEPTED)
def request_otp(
    payload: OtpRequestIn,
    session: DbSession,
    settings: SettingsDep,
    provider: OtpProviderDep,
) -> OtpRequestOut:
    """Send a login code to a phone number.

    Rate limited to ``OTP_MAX_REQUESTS_PER_HOUR`` per phone (5 by default); the
    response never includes the code.
    """
    try:
        grant = issue_code(session, settings, provider, payload.phone, payload.locale)
    except OtpRateLimited as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": exc.code, "retry_after_seconds": exc.retry_after_seconds},
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc
    except OtpDeliveryFailed as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": exc.code},
        ) from exc

    return OtpRequestOut(
        expires_in_seconds=grant.expires_in_seconds,
        resend_after_seconds=grant.resend_after_seconds,
    )


@router.post("/otp/verify", response_model=AuthResultOut)
def verify_otp(
    payload: OtpVerifyIn,
    session: DbSession,
    settings: SettingsDep,
) -> AuthResultOut:
    """Exchange a valid code for tokens, creating the citizen on first login.

    The consent text version must accompany a first login (DPDP notice); a
    mismatch returns ``consent_required`` with the version to show.
    """
    try:
        verify_code(session, settings, payload.phone, payload.code)
    except OtpRejected as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail={"code": exc.code}
        ) from exc

    phone_hash = hash_phone(payload.phone, settings.phone_hash_pepper)
    user = session.execute(select(User).where(User.phone_hash == phone_hash)).scalar_one_or_none()

    needs_consent = user is None or user.consent_version != settings.consent_version
    if needs_consent and payload.consent_version != settings.consent_version:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "consent_required", "version": settings.consent_version},
        )

    if user is None:
        user = User(
            phone_hash=phone_hash,
            phone_encrypted=PhoneCipher(settings.phone_encryption_key).encrypt(payload.phone),
            role=UserRole.CITIZEN,
            locale=payload.locale,
        )
        session.add(user)
        session.flush()

    if needs_consent:
        session.execute(
            pg_insert(Consent)
            .values(
                user_id=user.id,
                consent_version=settings.consent_version,
                locale=payload.locale,
            )
            .on_conflict_do_nothing(index_elements=["user_id", "consent_version"])
        )
        user.consent_given_at = utcnow()
        user.consent_version = settings.consent_version

    pair = issue_token_pair(session, settings, user)
    session.commit()

    return AuthResultOut(user=UserOut.model_validate(user), tokens=_token_pair_out(pair))


@router.post("/refresh", response_model=TokenPairOut)
def refresh_tokens(payload: RefreshIn, session: DbSession, settings: SettingsDep) -> TokenPairOut:
    """Rotate a refresh token: the presented one is revoked, a new pair is issued."""
    try:
        _, pair = rotate_refresh_token(session, settings, payload.refresh_token)
    except RefreshRejected as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail={"code": "refresh_invalid"}
        ) from exc
    return _token_pair_out(pair)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: RefreshIn, session: DbSession) -> Response:
    """Revoke a refresh token. Always 204, so logout is idempotent."""
    revoke_refresh_token(session, payload.refresh_token)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/staff/login", response_model=AuthResultOut)
def staff_login(payload: StaffLoginIn, session: DbSession, settings: SettingsDep) -> AuthResultOut:
    """Email + password (+ TOTP when enrolled) login for corporation staff."""
    try:
        user = authenticate_staff(
            session,
            settings,
            email=payload.email,
            password=payload.password,
            totp_code=payload.totp_code,
        )
    except TotpRequired as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail={"code": exc.code}
        ) from exc
    except TotpInvalid as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail={"code": exc.code}
        ) from exc
    except InvalidCredentials as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail={"code": exc.code}
        ) from exc

    pair = issue_token_pair(session, settings, user)
    session.commit()
    return AuthResultOut(user=UserOut.model_validate(user), tokens=_token_pair_out(pair))


@router.post("/totp/setup", response_model=TotpSetupOut)
def setup_totp(
    session: DbSession,
    settings: SettingsDep,
    user: User = StaffUser,
) -> TotpSetupOut:
    """Start TOTP enrolment for a staff account; nothing is enforced until confirm."""
    secret, uri = start_totp_enrollment(session, settings, user)
    session.commit()
    return TotpSetupOut(secret=secret, provisioning_uri=uri)


@router.post("/totp/confirm", status_code=status.HTTP_204_NO_CONTENT)
def confirm_totp(
    payload: TotpConfirmIn,
    session: DbSession,
    settings: SettingsDep,
    user: User = StaffUser,
) -> Response:
    """Activate the second factor once the app produces a valid code."""
    try:
        confirm_totp_enrollment(session, settings, user, payload.code)
    except TotpInvalid as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail={"code": exc.code}
        ) from exc
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@me_router.get("/me", response_model=UserOut)
def read_me(user: CurrentUser) -> UserOut:
    """Return the caller's own account."""
    return UserOut.model_validate(user)


@me_router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(user: CurrentUser, session: DbSession) -> Response:
    """Erase the caller's personal data (DPDP Act data-deletion request).

    The account row is kept - complaints and the append-only audit must stay
    valid - but the phone hash, encrypted phone, email, password, TOTP secret and
    display name are removed, every session is revoked and ``deleted_at`` is set.
    A later login with the same phone number creates a brand new account.
    """
    revoke_all_for_user(session, user.id)

    user.phone_hash = hashlib.sha256(f"deleted:{user.id}:{uuid4()}".encode()).hexdigest()
    user.phone_encrypted = None
    user.email = None
    user.password_hash = None
    user.totp_secret_encrypted = None
    user.totp_enabled = False
    user.display_name = None
    user.consent_given_at = None
    user.consent_version = None
    user.deleted_at = utcnow()
    session.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
