"""Citizen notification history and device registration.

``GET /notifications`` is scoped to the caller's own rows in the query itself, not
filtered afterwards, so no parameter can widen it. The history is written by
:mod:`app.notifications.service` at each milestone; this module only reads it.

``POST /notifications/devices`` stores the FCM token the app received. A token is
not a secret the API returns; it is accepted once, masked in logs, and never echoed.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.api.schemas.notification import DeviceIn, DeviceOut, NotificationOut
from app.notifications.service import list_for_user, register_device_token

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def my_notifications(
    session: DbSession,
    citizen: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[NotificationOut]:
    """List the caller's notifications, newest first, in the language sent."""
    rows = list_for_user(session, citizen, limit=limit, offset=offset)
    return [NotificationOut.model_validate(row) for row in rows]


@router.post("/devices", response_model=DeviceOut, status_code=status.HTTP_201_CREATED)
def register_device(
    payload: DeviceIn,
    session: DbSession,
    citizen: CurrentUser,
) -> DeviceOut:
    """Register or refresh this install's FCM token for the caller.

    Re-posting the same token updates its owner and ``last_seen_at`` instead of
    creating a second address, which is what a shared handset needs.
    """
    device = register_device_token(session, citizen, token=payload.token, platform=payload.platform)
    session.commit()
    return DeviceOut.model_validate(device)
