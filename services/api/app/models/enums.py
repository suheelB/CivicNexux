"""Controlled vocabularies stored in the database.

The **values** are what the database holds; changing a value needs a migration
that rewrites existing rows as well as the ``CHECK`` constraint.
"""

from __future__ import annotations

from enum import StrEnum


class ComplaintCategory(StrEnum):
    """Complaint categories the AI service may assign."""

    POTHOLE = "pothole"
    ROAD_DAMAGE = "road_damage"
    GARBAGE = "garbage"
    DRAINAGE = "drainage"
    WATER_LOGGING = "water_logging"
    OTHER = "other"


class PoiKind(StrEnum):
    """Sensitive places a complaint can be close to.

    Severity rises near a hospital (patients cannot be moved), a school (children
    cannot be moved) or a market (a crowd every week).
    """

    SCHOOL = "school"
    HOSPITAL = "hospital"
    MARKET = "market"


class Severity(StrEnum):
    """Severity buckets that accompany the 0-100 AI score."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ComplaintStatus(StrEnum):
    """Lifecycle of a complaint, oldest first.

    ``duplicate`` and ``rejected`` are terminal outcomes that are not resolutions.
    """

    SUBMITTED = "submitted"
    AI_VERIFIED = "ai_verified"
    # Chunk 6 chain: forwarded -> in_progress -> resolved -> reopened.
    FORWARDED = "forwarded"
    # ``dispatched`` and ``acknowledged`` were in the chunk-2 vocabulary. Nothing
    # writes them any more (dispatch sets ``forwarded``), but rows and CHECK
    # constraints may still hold them, so they stay and remain readable.
    DISPATCHED = "dispatched"
    ACKNOWLEDGED = "acknowledged"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    REOPENED = "reopened"
    CLOSED = "closed"
    DUPLICATE = "duplicate"
    REJECTED = "rejected"


class UserRole(StrEnum):
    """Who is acting.

    Citizens report problems; every other role is corporation staff. Staff roles
    map onto a department and are what the RBAC guard checks.
    """

    CITIZEN = "citizen"
    WARD_ENGINEER = "ward_engineer"
    SANITATION_OFFICER = "sanitation_officer"
    DRAINAGE_OFFICER = "drainage_officer"
    COMMISSIONER = "commissioner"
    SUPER_ADMIN = "super_admin"

    @classmethod
    def staff(cls) -> frozenset[UserRole]:
        """Return the roles that are corporation staff (everything but citizen)."""
        return frozenset(role for role in cls if role is not cls.CITIZEN)


class EventType(StrEnum):
    """What kind of change an audit row records."""

    CREATED = "created"
    STATUS_CHANGED = "status_changed"
    SEVERITY_OVERRIDDEN = "severity_overridden"
    DISPATCHED = "dispatched"
    DUPLICATE_LINKED = "duplicate_linked"
    PHOTO_ADDED = "photo_added"
    DATA_DELETION_REQUESTED = "data_deletion_requested"
    # The AI service answered and its verdict was stored.
    AI_ANALYZED = "ai_analyzed"
    # The AI service timed out or was down; medium severity and manual review.
    AI_FALLBACK = "ai_fallback"
    # Chunk 6: a department and officer were chosen by the routing table.
    ROUTED = "routed"
    # Every configured channel refused the message; the beat retries later.
    DISPATCH_FAILED = "dispatch_failed"
    # An SLA deadline is 75% used up; the officer was warned.
    SLA_WARNING = "sla_warning"
    # An SLA deadline passed; the supervisor was notified.
    SLA_BREACHED = "sla_breached"


class DispatchChannel(StrEnum):
    """How a complaint was sent to a department."""

    EMAIL = "email"
    WHATSAPP = "whatsapp"


class DispatchStatus(StrEnum):
    """Outcome of one dispatch attempt."""

    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class DispatchPurpose(StrEnum):
    """Why a message was sent, so one log table covers all outbound mail.

    The complaint itself is ``dispatch``; the SLA clock produces the other two.
    """

    DISPATCH = "dispatch"
    SLA_WARNING = "sla_warning"
    SLA_ESCALATION = "sla_escalation"


class NotificationKind(StrEnum):
    """Citizen milestones that produce one notification.

    These are the six moments chunk 7 promises: the report is received, it reaches
    a department, work starts, it is resolved, it is reopened, or another report is
    merged into it (and vice versa).
    """

    RECEIVED = "received"
    FORWARDED = "forwarded"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    REOPENED = "reopened"
    DUPLICATE_MERGED = "duplicate_merged"


class NotificationChannel(StrEnum):
    """How a notification reached (or was meant to reach) the citizen."""

    PUSH = "push"
    SMS = "sms"


class NotificationStatus(StrEnum):
    """Outcome of one notification.

    ``skipped`` is not a failure: the citizen simply has no device token and no
    reachable number, so nothing was addressed.
    """

    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    SKIPPED = "skipped"
