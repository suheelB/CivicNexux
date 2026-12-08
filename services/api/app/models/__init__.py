"""SQLAlchemy models.

Importing this package registers every table on ``Base.metadata``, which is what
Alembic compares against. Add new models here so migrations can see them.
"""

from __future__ import annotations

from app.models.auth import Consent, OtpChallenge, RefreshToken
from app.models.complaint import Complaint
from app.models.department import Department
from app.models.device import DeviceToken
from app.models.dispatch import DispatchLog
from app.models.enums import (
    ComplaintCategory,
    ComplaintStatus,
    DispatchChannel,
    DispatchPurpose,
    DispatchStatus,
    EventType,
    NotificationChannel,
    NotificationKind,
    NotificationStatus,
    PoiKind,
    Severity,
    UserRole,
)
from app.models.event import Event
from app.models.notification import Notification, NotificationDelivery
from app.models.officer import Officer
from app.models.poi import Poi
from app.models.routing import RoutingRule
from app.models.sla import SeverityOverride, SlaRule
from app.models.upvote import Upvote
from app.models.user import User
from app.models.ward import Ward

__all__ = [
    "Complaint",
    "Consent",
    "ComplaintCategory",
    "ComplaintStatus",
    "Department",
    "DeviceToken",
    "DispatchChannel",
    "DispatchLog",
    "DispatchPurpose",
    "DispatchStatus",
    "Event",
    "EventType",
    "Notification",
    "NotificationChannel",
    "NotificationDelivery",
    "NotificationKind",
    "NotificationStatus",
    "Officer",
    "OtpChallenge",
    "Poi",
    "PoiKind",
    "RefreshToken",
    "RoutingRule",
    "Severity",
    "SeverityOverride",
    "SlaRule",
    "Upvote",
    "User",
    "UserRole",
    "Ward",
]
