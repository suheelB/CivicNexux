"""Request dependencies: database session, current user, RBAC guard, OTP provider.

The rule from the product spec: AI output is decision support, but *authorisation*
is never advisory. Every protected route names the roles that may call it and gets
its user from :func:`get_current_user`; no route reads a role from the request body.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.providers import OtpProvider
from app.auth.tokens import TokenError, decode_access_token
from app.complaints.queue import AnalysisQueue
from app.complaints.storage import MediaStorage
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User

# auto_error=False so a missing header produces our own JSON body, not FastAPI's.
bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _unauthorized(detail: str) -> HTTPException:
    """Return a 401 with a stable machine-readable code."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": detail},
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: DbSession,
    settings: SettingsDep,
) -> User:
    """Return the account behind the bearer access token.

    Args:
        credentials: Parsed ``Authorization: Bearer`` header, when present.
        session: Database session.
        settings: Provides the JWT secret and issuer.

    Returns:
        User: The authenticated, non-deleted account.

    Raises:
        HTTPException: 401 when the token is missing, invalid or expired, or the
            account is gone or deleted.
    """
    if credentials is None or not credentials.credentials:
        raise _unauthorized("not_authenticated")

    try:
        claims = decode_access_token(credentials.credentials, settings)
    except TokenError:
        raise _unauthorized("token_invalid") from None

    user = session.get(User, claims.user_id)
    if user is None or user.is_deleted:
        raise _unauthorized("account_not_found")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*allowed: UserRole) -> Callable[..., User]:
    """Build a dependency that allows only the given roles.

    Usage::

        @router.get("/admin/staff", dependencies=[Depends(require_roles(UserRole.SUPER_ADMIN))])

    Args:
        allowed: Roles permitted to call the route.

    Returns:
        Callable: A FastAPI dependency returning the authorised user.

    Raises:
        HTTPException: 403 when the authenticated role is not allowed.
    """
    allowed_roles = frozenset(allowed)

    def guard(user: CurrentUser) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "role_forbidden",
                    "required_roles": sorted(r.value for r in allowed_roles),
                },
            )
        return user

    return guard


def require_staff() -> Callable[..., User]:
    """Return a dependency allowing any corporation staff role."""
    return require_roles(*sorted(UserRole.staff(), key=lambda role: role.value))


def get_otp_provider(request: Request) -> OtpProvider:
    """Return the OTP provider configured for this application instance."""
    provider: OtpProvider = request.app.state.otp_provider
    return provider


OtpProviderDep = Annotated[OtpProvider, Depends(get_otp_provider)]


def get_media_storage(request: Request) -> MediaStorage:
    """Return the object-storage backend configured for this application."""
    storage: MediaStorage = request.app.state.media_storage
    return storage


def get_analysis_queue(request: Request) -> AnalysisQueue:
    """Return the AI job queue configured for this application."""
    queue: AnalysisQueue = request.app.state.analysis_queue
    return queue


MediaStorageDep = Annotated[MediaStorage, Depends(get_media_storage)]
AnalyticsQueueDep = Annotated[AnalysisQueue, Depends(get_analysis_queue)]
