"""SLA deadlines, the 75% warning, breach escalation and reopening.

The deadline comes from ``sla_rules`` (category + severity, then category, then
severity, then the configured defaults of Critical 24 h / High 72 h / Medium 7 d /
Low 14 d). A Celery beat task runs :func:`run_sla_sweep` every 15 minutes:

* at 75% of the window the officer is warned once (``sla_warned_at``);
* once the deadline passes the supervisor is notified once (``escalated_at``), and
  the event says who was told.

Both notices are written to ``dispatch_log`` like any other outbound message, and
both stamp only on a successful send, so a mail outage retries on the next sweep
instead of silently marking a warning as delivered.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth.clock import utcnow
from app.complaint_text.facts import IST
from app.core.config import Settings
from app.dispatch.channels import Channel, OutboundMessage
from app.dispatch.delivery import Attempt, deliver
from app.models.complaint import Complaint
from app.models.department import Department
from app.models.enums import (
    ComplaintCategory,
    ComplaintStatus,
    DispatchChannel,
    DispatchPurpose,
    EventType,
    NotificationKind,
    Severity,
    UserRole,
)
from app.models.event import Event
from app.models.officer import Officer
from app.models.sla import SlaRule
from app.models.user import User
from app.notifications.service import notify_complaint
from app.status.machine import transition_status

logger = logging.getLogger(__name__)

#: Statuses whose clock is running.
OPEN_STATUSES = frozenset(
    {
        ComplaintStatus.FORWARDED,
        ComplaintStatus.IN_PROGRESS,
        ComplaintStatus.REOPENED,
    }
)

# TODO(kn-review): the SLA notice wording, pending Corporation sign-off.
_WARNING_SUBJECT_EN = "SLA warning: complaint #{complaint_id}"
_WARNING_SUBJECT_KN = "ಎಸ್‌ಎಲ್‌ಎ ಎಚ್ಚರಿಕೆ: ದೂರು #{complaint_id}"
_WARNING_BODY_EN = (
    "Complaint #{complaint_id} has used {percent}% of its SLA window and is due by "
    "{due} IST. Please update its status."
)
_WARNING_BODY_KN = (
    "ದೂರು #{complaint_id} ತನ್ನ ಎಸ್‌ಎಲ್‌ಎ ಅವಧಿಯ {percent}% ಬಳಸಿಕೊಂಡಿದೆ ಮತ್ತು "
    "{due} ಭಾರತೀಯ ಸಮಯದೊಳಗೆ ಪೂರ್ಣಗೊಳ್ಳಬೇಕು. ದಯವಿಟ್ಟು ಸ್ಥಿತಿಯನ್ನು ನವೀಕರಿಸಿ."
)
_BREACH_SUBJECT_EN = "SLA breached: complaint #{complaint_id}"
_BREACH_SUBJECT_KN = "ಎಸ್‌ಎಲ್‌ಎ ಉಲ್ಲಂಘನೆ: ದೂರು #{complaint_id}"
_BREACH_BODY_EN = (
    "Complaint #{complaint_id} passed its SLA deadline of {due} IST without being "
    "resolved. It is escalated to you as supervisor."
)
_BREACH_BODY_KN = (
    "ದೂರು #{complaint_id} {due} ಭಾರತೀಯ ಸಮಯದ ಗಡುವನ್ನು ಪೂರ್ಣಗೊಳಿಸದೆ ಉಲ್ಲಂಘಿಸಿದೆ. ಮೇಲ್ವಿಚಾರಕರಾಗಿ ಇದನ್ನು ನಿಮಗೆ ಏರಿಸಲಾಗಿದೆ."
)


def ist_text(moment: datetime) -> str:
    """Format an instant the way the notices print it.

    Args:
        moment: Timezone-aware instant.

    Returns:
        str: ``DD-MM-YYYY HH:MM`` in India Standard Time.
    """
    return moment.astimezone(IST).strftime("%d-%m-%Y %H:%M")


def _default_hours(settings: Settings, severity: Severity) -> int:
    """Return the configured fallback hours for a severity.

    Args:
        settings: SLA defaults.
        severity: Severity bucket.

    Returns:
        int: Hours allowed to resolve.
    """
    return {
        Severity.CRITICAL: settings.sla_hours_critical,
        Severity.HIGH: settings.sla_hours_high,
        Severity.MEDIUM: settings.sla_hours_medium,
        Severity.LOW: settings.sla_hours_low,
    }[severity]


def sla_hours(
    session: Session,
    settings: Settings,
    category: ComplaintCategory,
    severity: Severity,
) -> int:
    """Return the resolution window in hours for a complaint.

    The most specific active ``sla_rules`` row wins: category + severity, then
    category, then severity, then the settings defaults.

    Args:
        session: Open session.
        settings: Fallback hours.
        category: Complaint category.
        severity: Effective severity.

    Returns:
        int: Hours allowed to resolve.
    """
    statement = (
        select(SlaRule)
        .where(
            SlaRule.active.is_(True),
            or_(SlaRule.category.is_(None), SlaRule.category == category),
            or_(SlaRule.severity.is_(None), SlaRule.severity == severity),
        )
        .order_by(SlaRule.id)
    )
    rules = list(session.execute(statement).scalars())
    if not rules:
        return _default_hours(settings, severity)

    def specificity(rule: SlaRule) -> int:
        # A category rule outranks a severity-only rule when both match, matching
        # the documented fallback order (category + severity, category, severity).
        return 2 * int(rule.category is not None) + int(rule.severity is not None)

    best = max(rules, key=lambda rule: (specificity(rule), -rule.id))
    return best.hours


def warning_moment(complaint: Complaint, fraction: float) -> datetime | None:
    """Return when the warning is due, or ``None`` without a deadline.

    Args:
        complaint: Complaint with ``created_at`` and ``sla_due_at`` set.
        fraction: Point in the window to warn at (0.75 = 75%).

    Returns:
        datetime | None: The warning instant, or ``None``.
    """
    if complaint.sla_due_at is None:
        return None
    start = complaint.created_at
    window = complaint.sla_due_at - start
    if window <= timedelta(0):
        return complaint.sla_due_at
    return start + window * fraction


@dataclass(frozen=True, slots=True)
class SlaSweepResult:
    """What one sweep did.

    Attributes:
        checked: Open complaints examined.
        warnings: Warning notices delivered.
        escalations: Breach escalations delivered.
        failures: Notices that could not be delivered and will be retried.
    """

    checked: int
    warnings: int
    escalations: int
    failures: int


def _department_contact(session: Session, complaint: Complaint) -> Department | None:
    """Return the complaint's department row.

    Args:
        session: Open session.
        complaint: Complaint being swept.

    Returns:
        Department | None: The department, or ``None`` when routing never ran.
    """
    if complaint.department_id is None:
        return None
    return session.get(Department, complaint.department_id)


def _officer_contact(
    session: Session, complaint: Complaint, department: Department
) -> tuple[str | None, str | None]:
    """Return the email and WhatsApp of whoever owns the complaint now.

    Args:
        session: Open session.
        complaint: Complaint being swept.
        department: Its department.

    Returns:
        tuple[str | None, str | None]: Email and WhatsApp, falling back to the
        department inbox so a warning always has somewhere to go.
    """
    email = department.contact_email
    whatsapp = department.contact_whatsapp
    if complaint.officer_id is not None:
        officer = session.get(Officer, complaint.officer_id)
        if officer is not None:
            email = officer.email or email
            whatsapp = officer.whatsapp or whatsapp
    return email, whatsapp


def _supervisor_contact(
    session: Session, department: Department
) -> tuple[str | None, str | None, int | None]:
    """Return the supervisor's email, WhatsApp and officer id.

    A department-wide officer (no ward) is the supervisor; when none exists the
    commissioner is used; when no staff row has an email the department inbox is.

    Args:
        session: Open session.
        department: Department that missed the deadline.

    Returns:
        tuple[str | None, str | None, int | None]: Email, WhatsApp, officer id.
    """
    statement = (
        select(Officer)
        .where(Officer.department_id == department.id, Officer.active.is_(True))
        .order_by(Officer.ward_id.is_(None).desc(), Officer.id)
        .limit(1)
    )
    officer = session.execute(statement).scalar_one_or_none()
    if officer is not None and officer.email:
        return officer.email, officer.whatsapp, officer.id

    commissioner = session.execute(
        select(User)
        .where(User.role == UserRole.COMMISSIONER, User.email.is_not(None))
        .order_by(User.id)
        .limit(1)
    ).scalar_one_or_none()
    if commissioner is not None and commissioner.email:
        return (
            commissioner.email,
            officer.whatsapp if officer else None,
            officer.id if officer else None,
        )

    return (
        department.contact_email,
        officer.whatsapp if officer else None,
        officer.id if officer else None,
    )


def _notify(
    session: Session,
    settings: Settings,
    channels: Sequence[Channel],
    complaint: Complaint,
    *,
    department: Department,
    purpose: DispatchPurpose,
    subject_en: str,
    subject_kn: str,
    body_en: str,
    body_kn: str,
    email: str | None,
    whatsapp: str | None,
    now: datetime,
) -> list[Attempt]:
    """Send one SLA notice on every configured channel.

    Args:
        session: Open session.
        settings: Retry policy.
        channels: Channels to try.
        complaint: Complaint the notice is about.
        department: Department it belongs to.
        purpose: Warning or escalation.
        subject_en: English subject.
        subject_kn: Kannada subject.
        body_en: English body.
        body_kn: Kannada body.
        email: Email address, if any.
        whatsapp: WhatsApp number, if any.
        now: Current UTC time.

    Returns:
        list[Attempt]: Delivery results.
    """

    def message_for(channel: Channel) -> OutboundMessage | None:
        recipient = email if channel.name is DispatchChannel.EMAIL else whatsapp
        if not recipient:
            return None
        return OutboundMessage(
            recipient=recipient,
            subject_en=subject_en,
            subject_kn=subject_kn,
            body_en=body_en,
            body_kn=body_kn,
        )

    return deliver(
        session,
        settings,
        channels,
        complaint_id=complaint.id,
        department_id=department.id,
        purpose=purpose,
        message_for=message_for,
        now=now,
    )


def run_sla_sweep(
    session: Session,
    settings: Settings,
    channels: Sequence[Channel],
    *,
    now: datetime | None = None,
) -> SlaSweepResult:
    """Warn and escalate open complaints whose SLA clock has moved.

    Args:
        session: Open session; committed once at the end.
        settings: Warning fraction, defaults and retry policy.
        channels: Channels used for notices.
        now: Current UTC time, injected for tests.

    Returns:
        SlaSweepResult: Counts for the task log.
    """
    timestamp = now or utcnow()
    fraction = settings.sla_warning_fraction
    complaints = list(
        session.execute(
            select(Complaint)
            .where(
                Complaint.status.in_(OPEN_STATUSES),
                Complaint.sla_due_at.is_not(None),
            )
            .order_by(Complaint.id)
        ).scalars()
    )

    warnings = 0
    escalations = 0
    failures = 0

    for complaint in complaints:
        department = _department_contact(session, complaint)
        if department is None:
            failures += 1
            continue

        due = complaint.sla_due_at
        assert due is not None  # filtered in SQL; keeps mypy honest
        breached = timestamp >= due

        if breached and complaint.escalated_at is None:
            email, whatsapp, supervisor_id = _supervisor_contact(session, department)
            attempts = _notify(
                session,
                settings,
                channels,
                complaint,
                department=department,
                purpose=DispatchPurpose.SLA_ESCALATION,
                subject_en=_BREACH_SUBJECT_EN.format(complaint_id=complaint.id),
                subject_kn=_BREACH_SUBJECT_KN.format(complaint_id=complaint.id),
                body_en=_BREACH_BODY_EN.format(complaint_id=complaint.id, due=ist_text(due)),
                body_kn=_BREACH_BODY_KN.format(complaint_id=complaint.id, due=ist_text(due)),
                email=email,
                whatsapp=whatsapp,
                now=timestamp,
            )
            if any(attempt.ok for attempt in attempts):
                complaint.escalated_at = timestamp
                escalations += 1
                session.add(
                    Event(
                        complaint_id=complaint.id,
                        event_type=EventType.SLA_BREACHED,
                        actor_id=None,
                        actor_role=None,
                        payload={
                            "department_id": department.id,
                            "supervisor_officer_id": supervisor_id,
                            "sla_due_at": due.isoformat(),
                            "channels": [
                                attempt.channel.value for attempt in attempts if attempt.ok
                            ],
                        },
                        created_at=timestamp,
                    )
                )
            else:
                failures += 1
            continue

        moment = warning_moment(complaint, fraction)
        if (
            not breached
            and complaint.sla_warned_at is None
            and moment is not None
            and timestamp >= moment
        ):
            email, whatsapp = _officer_contact(session, complaint, department)
            percent = int(round(fraction * 100))
            attempts = _notify(
                session,
                settings,
                channels,
                complaint,
                department=department,
                purpose=DispatchPurpose.SLA_WARNING,
                subject_en=_WARNING_SUBJECT_EN.format(complaint_id=complaint.id),
                subject_kn=_WARNING_SUBJECT_KN.format(complaint_id=complaint.id),
                body_en=_WARNING_BODY_EN.format(
                    complaint_id=complaint.id, percent=percent, due=ist_text(due)
                ),
                body_kn=_WARNING_BODY_KN.format(
                    complaint_id=complaint.id, percent=percent, due=ist_text(due)
                ),
                email=email,
                whatsapp=whatsapp,
                now=timestamp,
            )
            if any(attempt.ok for attempt in attempts):
                complaint.sla_warned_at = timestamp
                warnings += 1
                session.add(
                    Event(
                        complaint_id=complaint.id,
                        event_type=EventType.SLA_WARNING,
                        actor_id=None,
                        actor_role=None,
                        payload={
                            "department_id": department.id,
                            "officer_id": complaint.officer_id,
                            "percent": percent,
                            "sla_due_at": due.isoformat(),
                            "channels": [
                                attempt.channel.value for attempt in attempts if attempt.ok
                            ],
                        },
                        created_at=timestamp,
                    )
                )
            else:
                failures += 1

    session.commit()
    logger.info(
        "sla sweep: checked=%s warned=%s escalated=%s failed=%s",
        len(complaints),
        warnings,
        escalations,
        failures,
    )
    return SlaSweepResult(
        checked=len(complaints),
        warnings=warnings,
        escalations=escalations,
        failures=failures,
    )


def reopen_complaint(
    session: Session,
    settings: Settings,
    complaint: Complaint,
    *,
    actor: User,
    reason: str,
    now: datetime | None = None,
) -> Event | None:
    """Reopen a resolved complaint and give it a fresh SLA window.

    The new deadline starts at the reopen, not at the original report, otherwise a
    complaint reopened a month later would be born already breached.

    Args:
        session: Open session; the caller commits.
        settings: Default hours and the ``sla_rules`` fallback.
        complaint: Complaint to reopen; must be ``resolved``.
        actor: Staff member reopening it.
        reason: Why it is reopened; stored in the event.
        now: Current UTC time, injected for tests.

    Returns:
        Event | None: The ``status_changed`` event, or ``None`` when it was already
        reopened.

    Raises:
        app.status.machine.IllegalStatusTransition: The complaint is not resolved.
    """
    timestamp = now or utcnow()
    event = transition_status(
        session,
        complaint,
        ComplaintStatus.REOPENED,
        actor=actor,
        note=reason,
        now=timestamp,
    )
    if event is None:
        return None

    severity = complaint.severity or complaint.ai_severity or Severity.MEDIUM
    hours = sla_hours(session, settings, complaint.category, severity)
    complaint.sla_due_at = timestamp + timedelta(hours=hours)
    complaint.sla_warned_at = None
    complaint.escalated_at = None
    session.flush()

    # The citizen reported the problem again by reopening it, so they are owed an
    # acknowledgement that the clock has restarted. notify_complaint commits.
    notify_complaint(session, settings, complaint, NotificationKind.REOPENED)
    return event
