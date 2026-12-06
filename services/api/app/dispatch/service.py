"""Turn a verified complaint into a dispatched, deadline-bearing ticket.

:func:`dispatch_complaint` is the whole path in one place:

1. refuse anything already resolved, closed, duplicate or rejected;
2. route it (category + ward + road owner) to a department and officer;
3. compose the bilingual letter chunk 4 already builds, or a fact-only notice for a
   category that has no letter template yet;
4. send it on every configured channel, logging each attempt in ``dispatch_log``;
5. stamp the department, officer and SLA deadline and move the status to
   ``forwarded`` - only if at least one channel accepted the message.

A ticket whose sends all failed stays ``ai_verified`` with retry timestamps on its
failed rows, so :func:`due_dispatch_retries` (run by Celery beat) picks it up again
instead of the citizen losing their complaint to a mail outage.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import cast, exists, func, select
from sqlalchemy.orm import Session, aliased

from app.auth.clock import utcnow
from app.complaint_text import (
    BilingualText,
    ComplaintFacts,
    DepartmentContact,
    UnroutedCategory,
    category_label,
    render_letter,
    severity_label,
)
from app.core.config import Settings
from app.dispatch.channels import Channel, OutboundMessage
from app.dispatch.delivery import Attempt, deliver
from app.models.complaint import Complaint
from app.models.department import Department
from app.models.dispatch import DispatchLog
from app.models.enums import (
    ComplaintCategory,
    ComplaintStatus,
    DispatchChannel,
    DispatchPurpose,
    DispatchStatus,
    EventType,
    NotificationKind,
    Severity,
)
from app.models.event import Event
from app.models.officer import Officer
from app.models.ward import Ward
from app.notifications.service import notify_complaint
from app.routing.engine import NoRoute, resolve_route
from app.sla.service import sla_hours
from app.status.machine import transition_status

logger = logging.getLogger(__name__)

#: Statuses that must never be dispatched by the routing engine.
_NOT_DISPATCHABLE = frozenset(
    {
        ComplaintStatus.RESOLVED,
        ComplaintStatus.CLOSED,
        ComplaintStatus.DUPLICATE,
        ComplaintStatus.REJECTED,
    }
)

# TODO(kn-review): the labels of the fact-only notice, pending Corporation sign-off.
_NOTICE_LABELS: dict[str, tuple[str, str]] = {
    "title": ("Complaint", "ದೂರು"),
    "location": ("Location", "ಸ್ಥಳ"),
    "map": ("Map", "ನಕ್ಷೆ"),
    "severity": ("Severity", "ತೀವ್ರತೆ"),
    "reported": ("Reported", "ದಾಖಲಿಸಿದ ದಿನಾಂಕ"),
    "description": ("Description", "ವಿವರಣೆ"),
}


@dataclass(frozen=True, slots=True)
class ComposedMessage:
    """The bilingual message for one complaint.

    Attributes:
        subject_en: English subject.
        subject_kn: Kannada subject.
        body_en: English body.
        body_kn: Kannada body.
        used_template: ``True`` when the formal letter rendered; ``False`` when the
            category has no letter yet and the fact-only notice was used.
    """

    subject_en: str
    subject_kn: str
    body_en: str
    body_kn: str
    used_template: bool


@dataclass(frozen=True, slots=True)
class DispatchOutcome:
    """What one dispatch attempt achieved.

    Attributes:
        complaint_id: Complaint that was processed.
        dispatched: ``True`` when at least one channel accepted the message.
        reason: ``sent``, ``already_dispatched``, ``not_dispatchable``, ``no_route``,
            ``ward_missing``, ``department_missing`` or ``all_channels_failed``.
        department_id: Department chosen by routing, when routing succeeded.
        officer_id: Officer chosen by routing, when one was named.
        sla_due_at: Deadline stamped on the complaint, when dispatch succeeded.
        attempts: Per-channel results, in channel order.
    """

    complaint_id: int
    dispatched: bool
    reason: str
    department_id: int | None = None
    officer_id: int | None = None
    sla_due_at: datetime | None = None
    attempts: tuple[Attempt, ...] = ()


class DispatchImpossible(LookupError):
    """Raised internally when a complaint cannot be composed for sending.

    Attributes:
        reason: Machine-readable cause (``ward_missing``/``department_missing``).
    """

    def __init__(self, reason: str) -> None:
        """Record why the message cannot be built.

        Args:
            reason: Machine-readable cause.
        """
        self.reason = reason
        super().__init__(f"cannot dispatch complaint: {reason}")


_LATITUDE = func.ST_Y(cast(Complaint.location, Geometry))
_LONGITUDE = func.ST_X(cast(Complaint.location, Geometry))


def _position(session: Session, complaint_id: int) -> tuple[float, float]:
    """Return the complaint's coordinates.

    Args:
        session: Open session.
        complaint_id: Complaint to read.

    Returns:
        tuple[float, float]: Latitude and longitude in degrees.

    Raises:
        DispatchImpossible: The row vanished between queries.
    """
    row = session.execute(
        select(_LATITUDE, _LONGITUDE).where(Complaint.id == complaint_id)
    ).one_or_none()
    if row is None:  # pragma: no cover - the caller just loaded the complaint
        raise DispatchImpossible("complaint_missing")
    return float(row[0]), float(row[1])


def _facts(session: Session, complaint: Complaint, department: Department) -> ComplaintFacts:
    """Build the frozen facts a letter needs from the stored complaint.

    Args:
        session: Open session.
        complaint: Complaint being dispatched.
        department: Department the complaint is addressed to.

    Returns:
        ComplaintFacts: Values exactly as recorded.

    Raises:
        DispatchImpossible: The complaint has no ward, so no letter can name one.
    """
    if complaint.ward_id is None:
        raise DispatchImpossible("ward_missing")
    ward = session.get(Ward, complaint.ward_id)
    if ward is None:  # pragma: no cover - foreign key keeps this impossible
        raise DispatchImpossible("ward_missing")

    latitude, longitude = _position(session, complaint.id)
    severity = complaint.severity or complaint.ai_severity or Severity.MEDIUM
    score = complaint.ai_score if complaint.ai_score is not None else 50
    contact = DepartmentContact(
        code=department.code,
        name_en=department.name_en,
        name_kn=department.name_kn,
        contact_email=department.contact_email,
    )
    return ComplaintFacts(
        complaint_id=complaint.id,
        category=complaint.category,
        severity=severity,
        severity_score=int(score),
        latitude=latitude,
        longitude=longitude,
        ward_number=ward.ward_number,
        ward_code=ward.code,
        ward_name_en=ward.name_en,
        ward_name_kn=ward.name_kn,
        department=contact,
        reported_at=complaint.created_at,
        description=complaint.text_note,
    )


def _category_label(category: ComplaintCategory, locale: str) -> str:
    """Name a category in a notice, including categories with no glossary term.

    The chunk-4 glossary covers the three categories that have letter templates. A
    notice for ``water_logging`` must not crash, and it must not invent a Kannada
    word, so it falls back to a neutral phrase that is true of any report.

    Args:
        category: Category to name.
        locale: ``en`` or ``kn``.

    Returns:
        str: The glossary term when one exists, otherwise the neutral phrase.
    """
    try:
        return category_label(category, locale)
    except KeyError:
        # TODO(kn-review): neutral fallback wording pending Corporation sign-off.
        return "reported problem" if locale == "en" else "ವರದಿ ಮಾಡಿದ ಸಮಸ್ಯೆ"


def _notice(facts: ComplaintFacts) -> ComposedMessage:
    """Compose a fact-only bilingual notice, for categories with no letter.

    It deliberately contains no category-specific sentence: the letter templates
    refuse those categories rather than describe the problem wrongly, and this notice
    states only what the database holds.

    Args:
        facts: Values to print.

    Returns:
        ComposedMessage: Both languages.
    """

    def line(locale: str, key: str) -> str:
        english, kannada = _NOTICE_LABELS[key]
        return f"{english if locale == 'en' else kannada}: "

    severity = facts.severity
    body_en = "\n".join(
        [
            f"{line('en', 'title')}#{facts.complaint_id} - {_category_label(facts.category, 'en')}",
            facts.ward_line("en"),
            f"{line('en', 'location')}{facts.coordinates_text}",
            f"{line('en', 'map')}{facts.maps_url}",
            f"{line('en', 'severity')}{severity_label(severity, 'en')} ({facts.severity_text})",
            f"{line('en', 'reported')}{facts.reported_on}",
            f"{line('en', 'description')}{facts.description_text('en')}",
        ]
    )
    body_kn = "\n".join(
        [
            f"{line('kn', 'title')}#{facts.complaint_id} - {_category_label(facts.category, 'kn')}",
            facts.ward_line("kn"),
            f"{line('kn', 'location')}{facts.coordinates_text}",
            f"{line('kn', 'map')}{facts.maps_url}",
            f"{line('kn', 'severity')}{severity_label(severity, 'kn')} ({facts.severity_text})",
            f"{line('kn', 'reported')}{facts.reported_on}",
            f"{line('kn', 'description')}{facts.description_text('kn')}",
        ]
    )
    subject_en = (
        f"[Civic Nexus] {_category_label(facts.category, 'en')} - complaint #{facts.complaint_id}"
    )
    subject_kn = f"[ಸಿವಿಕ್ ನೆಕ್ಸಸ್] {_category_label(facts.category, 'kn')} - ದೂರು #{facts.complaint_id}"
    return ComposedMessage(
        subject_en=subject_en,
        subject_kn=subject_kn,
        body_en=body_en,
        body_kn=body_kn,
        used_template=False,
    )


def compose_message(
    session: Session, complaint: Complaint, department: Department
) -> ComposedMessage:
    """Compose the bilingual message for a complaint.

    Args:
        session: Open session.
        complaint: Complaint being dispatched.
        department: Department that receives it.

    Returns:
        ComposedMessage: The formal letter when the category has a template, else the
        fact-only notice.

    Raises:
        DispatchImpossible: A fact the message must state is missing (no ward).
    """
    facts = _facts(session, complaint, department)
    try:
        letter = render_letter(facts)
    except UnroutedCategory:
        return _notice(facts)
    return ComposedMessage(
        subject_en=letter.subject.en,
        subject_kn=letter.subject.kn,
        body_en=letter.body.en,
        body_kn=letter.body.kn,
        used_template=True,
    )


def _recipients(
    session: Session, complaint: Complaint, department: Department
) -> tuple[str | None, str | None]:
    """Return the department's email and WhatsApp addresses for a complaint.

    Args:
        session: Open session.
        complaint: Complaint being sent.
        department: Department that receives it.

    Returns:
        tuple[str | None, str | None]: Email (usually always present) and WhatsApp
        number (optional; the officer's number wins when routing named one).
    """
    whatsapp = department.contact_whatsapp
    if complaint.officer_id is not None:
        officer = session.get(Officer, complaint.officer_id)
        if officer is not None and officer.whatsapp:
            whatsapp = officer.whatsapp
    return department.contact_email, whatsapp


def _message_for(
    channel: Channel,
    composed: ComposedMessage,
    email: str | None,
    whatsapp: str | None,
) -> OutboundMessage | None:
    """Build the channel-specific message, or ``None`` when it has no address.

    Args:
        channel: Channel about to be used.
        composed: Bilingual subject and body.
        email: Email address, if known.
        whatsapp: WhatsApp number, if known.

    Returns:
        OutboundMessage | None: The message, or ``None`` to skip the channel.
    """
    recipient = email if channel.name is DispatchChannel.EMAIL else whatsapp
    if not recipient:
        return None
    return OutboundMessage(
        recipient=recipient,
        subject_en=composed.subject_en,
        subject_kn=composed.subject_kn,
        body_en=composed.body_en,
        body_kn=composed.body_kn,
    )


def _already_sent(session: Session, complaint_id: int) -> bool:
    """Return whether a dispatch email/WhatsApp message already succeeded.

    Args:
        session: Open session.
        complaint_id: Complaint to check.

    Returns:
        bool: ``True`` when at least one dispatch channel accepted the complaint.
    """
    statement = (
        select(DispatchLog.id)
        .where(
            DispatchLog.complaint_id == complaint_id,
            DispatchLog.purpose == DispatchPurpose.DISPATCH,
            DispatchLog.status == DispatchStatus.SENT,
        )
        .limit(1)
    )
    return session.execute(statement).first() is not None


def _event(
    session: Session,
    complaint: Complaint,
    event_type: EventType,
    payload: dict[str, Any],
    now: datetime,
) -> None:
    """Append one system event to the audit trail.

    Args:
        session: Open session.
        complaint: Complaint the event belongs to.
        event_type: Kind of event.
        payload: Extra context; never PII.
        now: Event timestamp.
    """
    session.add(
        Event(
            complaint_id=complaint.id,
            event_type=event_type,
            actor_id=None,
            actor_role=None,
            payload=payload,
            created_at=now,
        )
    )
    session.flush()


def dispatch_complaint(
    session: Session,
    settings: Settings,
    complaint: Complaint,
    channels: Sequence[Channel],
    *,
    now: datetime | None = None,
) -> DispatchOutcome:
    """Route and send one complaint; commit the result.

    Args:
        session: Open session; committed here.
        settings: Retry policy and SLA defaults.
        complaint: Complaint to dispatch.
        channels: Channels to send on (email first in production wiring).
        now: Current UTC time, injected for tests.

    Returns:
        DispatchOutcome: What happened, including every channel attempt.
    """
    timestamp = now or utcnow()

    if complaint.status in _NOT_DISPATCHABLE:
        return DispatchOutcome(
            complaint_id=complaint.id,
            dispatched=False,
            reason="not_dispatchable",
        )
    if _already_sent(session, complaint.id):
        return DispatchOutcome(
            complaint_id=complaint.id,
            dispatched=False,
            reason="already_dispatched",
            department_id=complaint.department_id,
            officer_id=complaint.officer_id,
            sla_due_at=complaint.sla_due_at,
        )

    try:
        route = resolve_route(
            session,
            category=complaint.category,
            ward_id=complaint.ward_id,
            road_owner=complaint.road_owner,
        )
    except NoRoute:
        _event(
            session,
            complaint,
            EventType.DISPATCH_FAILED,
            {
                "reason": "no_route",
                "category": complaint.category.value,
                "ward_id": complaint.ward_id,
            },
            timestamp,
        )
        session.commit()
        return DispatchOutcome(complaint_id=complaint.id, dispatched=False, reason="no_route")

    department = session.get(Department, route.department_id)
    if department is None:  # pragma: no cover - foreign key keeps this impossible
        session.commit()
        return DispatchOutcome(
            complaint_id=complaint.id, dispatched=False, reason="department_missing"
        )

    try:
        composed = compose_message(session, complaint, department)
    except DispatchImpossible as exc:
        _event(session, complaint, EventType.DISPATCH_FAILED, {"reason": exc.reason}, timestamp)
        session.commit()
        return DispatchOutcome(complaint_id=complaint.id, dispatched=False, reason=exc.reason)

    email, whatsapp = _recipients(session, complaint, department)
    attempts = deliver(
        session,
        settings,
        channels,
        complaint_id=complaint.id,
        department_id=department.id,
        purpose=DispatchPurpose.DISPATCH,
        message_for=lambda channel: _message_for(channel, composed, email, whatsapp),
        now=timestamp,
    )
    sent = [attempt for attempt in attempts if attempt.ok]

    payload: dict[str, Any] = {
        "channels": [attempt.channel.value for attempt in sent],
        "attempts": [
            {
                "channel": attempt.channel.value,
                "attempt": attempt.attempt,
                "ok": attempt.ok,
                "error": attempt.error,
            }
            for attempt in attempts
        ],
        "used_template": composed.used_template,
    }

    if not sent:
        _event(
            session,
            complaint,
            EventType.DISPATCH_FAILED,
            payload | {"reason": "all_channels_failed"},
            timestamp,
        )
        session.commit()
        return DispatchOutcome(
            complaint_id=complaint.id,
            dispatched=False,
            reason="all_channels_failed",
            department_id=department.id,
            officer_id=route.officer_id,
            attempts=tuple(attempts),
        )

    complaint.department_id = department.id
    complaint.officer_id = route.officer_id
    if complaint.sla_due_at is None:
        severity = complaint.severity or complaint.ai_severity or Severity.MEDIUM
        hours = sla_hours(session, settings, complaint.category, severity)
        complaint.sla_due_at = timestamp + timedelta(hours=hours)

    _event(
        session,
        complaint,
        EventType.ROUTED,
        {
            "department_id": department.id,
            "officer_id": route.officer_id,
            "rule_id": route.rule_id,
            "specificity": route.specificity,
            "road_owner": complaint.road_owner,
        },
        timestamp,
    )
    transition_status(session, complaint, ComplaintStatus.FORWARDED, actor=None, now=timestamp)
    _event(session, complaint, EventType.DISPATCHED, payload, timestamp)
    session.commit()

    # The department was told by email/WhatsApp; now the citizen is told, in their
    # own language, that the report has reached someone responsible.
    notify_complaint(session, settings, complaint, NotificationKind.FORWARDED)

    logger.info(
        "complaint %s dispatched to department %s via %s",
        complaint.id,
        department.code,
        ", ".join(attempt.channel.value for attempt in sent),
    )
    return DispatchOutcome(
        complaint_id=complaint.id,
        dispatched=True,
        reason="sent",
        department_id=department.id,
        officer_id=route.officer_id,
        sla_due_at=complaint.sla_due_at,
        attempts=tuple(attempts),
    )


def due_dispatch_retries(
    session: Session, settings: Settings, *, now: datetime | None = None
) -> list[int]:
    """Return complaint ids whose next send attempt is due.

    Args:
        session: Open session.
        settings: Attempt cap (a row at the cap is not retried).
        now: Current UTC time.

    Returns:
        list[int]: Complaint ids, oldest first, without duplicates.
    """
    timestamp = now or utcnow()
    sent_complaints = select(DispatchLog.complaint_id).where(
        DispatchLog.purpose == DispatchPurpose.DISPATCH,
        DispatchLog.status == DispatchStatus.SENT,
    )
    # Only the newest attempt per channel counts. An older failed row keeps its
    # timestamp for the audit, but retrying it after a later attempt would report
    # "attempt 2" twice and ignore the cap.
    newer = aliased(DispatchLog)
    is_latest = ~exists(
        select(newer.id).where(
            newer.complaint_id == DispatchLog.complaint_id,
            newer.purpose == DispatchLog.purpose,
            newer.channel == DispatchLog.channel,
            newer.attempt > DispatchLog.attempt,
        )
    )
    statement = (
        select(DispatchLog.complaint_id)
        .where(
            DispatchLog.purpose == DispatchPurpose.DISPATCH,
            DispatchLog.status == DispatchStatus.FAILED,
            DispatchLog.next_attempt_at.is_not(None),
            DispatchLog.next_attempt_at <= timestamp,
            DispatchLog.attempt < settings.dispatch_max_attempts,
            DispatchLog.complaint_id.notin_(sent_complaints),
            is_latest,
        )
        .distinct()
        .order_by(DispatchLog.complaint_id)
    )
    return [int(complaint_id) for complaint_id in session.execute(statement).scalars()]


def retry_due_dispatches(
    session: Session,
    settings: Settings,
    channels: Callable[[], Sequence[Channel]],
    *,
    now: datetime | None = None,
) -> list[DispatchOutcome]:
    """Retry every complaint whose backoff has elapsed.

    Args:
        session: Open session; each dispatch commits its own result.
        settings: Retry policy.
        channels: Builds the channel list (called once).
        now: Current UTC time.

    Returns:
        list[DispatchOutcome]: One outcome per complaint that was retried.
    """
    timestamp = now or utcnow()
    ids = due_dispatch_retries(session, settings, now=timestamp)
    if not ids:
        return []
    channel_list = channels()
    outcomes: list[DispatchOutcome] = []
    for complaint_id in ids:
        complaint = session.get(Complaint, complaint_id)
        if complaint is None:  # pragma: no cover - rows are not deleted
            continue
        outcomes.append(
            dispatch_complaint(session, settings, complaint, channel_list, now=timestamp)
        )
    return outcomes


def subject_for(complaint: Complaint, department: Department) -> BilingualText:
    """Return a bilingual subject without sending anything (used by the dashboard).

    Args:
        complaint: Complaint to describe.
        department: Department that will receive it.

    Returns:
        BilingualText: Subject line in both languages.
    """
    return BilingualText(
        en=f"[Civic Nexus] {category_label(complaint.category, 'en')} - complaint #{complaint.id}",
        kn=(f"[ಸಿವಿಕ್ ನೆಕ್ಸಸ್] {category_label(complaint.category, 'kn')} - ದೂರು #{complaint.id}"),
    )
