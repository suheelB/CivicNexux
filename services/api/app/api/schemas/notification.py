"""Request and response models for citizen notifications."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import NotificationChannel, NotificationKind, NotificationStatus


class NotificationOut(BaseModel):
    """One stored notification, in the language it was sent.

    The body is returned as written, not re-rendered: editing a template later must
    not rewrite history.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    complaint_id: int
    kind: NotificationKind
    locale: str
    title: str
    body: str
    channel: NotificationChannel | None = None
    status: NotificationStatus
    sent_at: datetime | None = None
    created_at: datetime


class DeviceIn(BaseModel):
    """A push token handed over by the mobile app."""

    token: str = Field(min_length=8, max_length=512, description="FCM registration token.")
    platform: Literal["android", "ios", "web"] = Field(
        default="android", description="Platform the install runs on."
    )


class DeviceOut(BaseModel):
    """The registration the API stored."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    platform: str
    active: bool
    last_seen_at: datetime
