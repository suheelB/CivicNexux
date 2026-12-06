"""Builders shared by the chunk-6 tests: departments, officers, rules, complaints.

Kept out of ``conftest.py`` so the chunk-3 and chunk-5 fixtures stay untouched.
"""

from __future__ import annotations

from datetime import datetime

from app.auth.clock import utcnow
from app.dispatch.channels import OutboundMessage, SendResult
from app.models.complaint import Complaint
from app.models.department import Department
from app.models.dispatch import DispatchLog
from app.models.enums import (
    ComplaintCategory,
    ComplaintStatus,
    DispatchChannel,
    Severity,
)
from app.models.event import Event
from app.models.officer import Officer
from app.models.routing import RoutingRule
from app.models.user import User
from sqlalchemy import func, select
from sqlalchemy.orm import Session

#: A point inside the first sample ward (Gandhi Nagar).
LATITUDE = 14.4610
LONGITUDE = 75.9185


class FakeChannel:
    """A channel that records messages and can fail a fixed number of times."""

    def __init__(self, name: DispatchChannel, *, fail_times: int = 0) -> None:
        """Configure the channel.

        Args:
            name: Email or WhatsApp.
            fail_times: How many leading calls return a failure.
        """
        self.name = name
        self.fail_times = fail_times
        self.calls: list[OutboundMessage] = []
        self.sent: list[OutboundMessage] = []
        self._failures = 0

    def send(self, message: OutboundMessage) -> SendResult:
        """Record the message and fail while ``fail_times`` is not exhausted.

        Args:
            message: Message being "sent".

        Returns:
            SendResult: Failure with ``smtp down`` or success.
        """
        self.calls.append(message)
        if self._failures < self.fail_times:
            self._failures += 1
            return SendResult(ok=False, error="smtp down")
        self.sent.append(message)
        return SendResult(ok=True, provider_message_id=f"fake-{len(self.calls)}")


def department(session: Session, code: str = "roads") -> Department:
    """Return a seeded department by code.

    Args:
        session: Open session.
        code: ``roads``, ``health_sanitation`` or ``drainage``.

    Returns:
        Department: The row.
    """
    return session.execute(select(Department).where(Department.code == code)).scalar_one()


def make_officer(
    session: Session,
    department_row: Department,
    *,
    ward_id: int | None = None,
    email: str | None = "officer@davanagerecity.example",
    whatsapp: str | None = None,
    active: bool = True,
) -> Officer:
    """Insert an officer.

    Args:
        session: Open session.
        department_row: Department the officer belongs to.
        ward_id: Ward covered, or ``None`` for a department-wide role.
        email: Contact mailbox.
        whatsapp: E.164 number, if any.
        active: Whether the officer is on duty.

    Returns:
        Officer: The stored row.
    """
    officer = Officer(
        department_id=department_row.id,
        ward_id=ward_id,
        full_name="Test Officer",
        email=email,
        whatsapp=whatsapp,
        active=active,
    )
    session.add(officer)
    session.flush()
    return officer


def make_rule(
    session: Session,
    *,
    department_id: int,
    category: ComplaintCategory | None = None,
    ward_id: int | None = None,
    road_owner: str | None = None,
    officer_id: int | None = None,
    priority: int = 0,
    active: bool = True,
) -> RoutingRule:
    """Insert a routing rule.

    Args:
        session: Open session.
        department_id: Department that receives the complaint.
        category: Category to match, or ``None`` for any.
        ward_id: Ward to match, or ``None`` for any.
        road_owner: Road owner to match, or ``None`` for any.
        officer_id: Named officer, if any.
        priority: Tie-break, higher first.
        active: Whether the rule is in force.

    Returns:
        RoutingRule: The stored row.
    """
    rule = RoutingRule(
        category=category,
        ward_id=ward_id,
        road_owner=road_owner,
        department_id=department_id,
        officer_id=officer_id,
        priority=priority,
        active=active,
    )
    session.add(rule)
    session.flush()
    return rule


def make_complaint(
    session: Session,
    citizen: User,
    ward_id: int | None,
    *,
    category: ComplaintCategory = ComplaintCategory.POTHOLE,
    status: ComplaintStatus = ComplaintStatus.AI_VERIFIED,
    severity: Severity = Severity.HIGH,
    created_at: datetime | None = None,
    sla_due_at: datetime | None = None,
    department_id: int | None = None,
    officer_id: int | None = None,
    road_owner: str | None = None,
    after_photo_url: str | None = None,
) -> Complaint:
    """Insert a complaint with the fields chunk 6 reads.

    Args:
        session: Open session.
        citizen: Owner account.
        ward_id: Ward id, or ``None`` to test the missing-ward path.
        category: Complaint category.
        status: Starting status.
        severity: Effective severity.
        created_at: Report time; defaults to now.
        sla_due_at: Deadline, when the test sets one.
        department_id: Department, when already routed.
        officer_id: Officer, when already routed.
        road_owner: Road owner dimension.
        after_photo_url: Proof photo key, when resolving.

    Returns:
        Complaint: The stored row.
    """
    complaint = Complaint(
        user_id=citizen.id,
        location=func.ST_GeogFromText(f"SRID=4326;POINT({LONGITUDE} {LATITUDE})"),
        category=category,
        status=status,
        severity=severity,
        ai_severity=severity,
        ai_score=80,
        ward_id=ward_id,
        department_id=department_id,
        officer_id=officer_id,
        road_owner=road_owner,
        after_photo_url=after_photo_url,
        created_at=created_at or utcnow(),
        sla_due_at=sla_due_at,
        text_note="Water collects here after rain.",
    )
    session.add(complaint)
    session.flush()
    return complaint


def events_for(session: Session, complaint_id: int) -> list[Event]:
    """Return a complaint's audit rows, oldest first.

    Args:
        session: Open session.
        complaint_id: Complaint to read.

    Returns:
        list[Event]: Events ordered by id.
    """
    return list(
        session.execute(
            select(Event).where(Event.complaint_id == complaint_id).order_by(Event.id)
        ).scalars()
    )


def logs_for(session: Session, complaint_id: int) -> list[DispatchLog]:
    """Return a complaint's dispatch attempts, oldest first.

    Args:
        session: Open session.
        complaint_id: Complaint to read.

    Returns:
        list[DispatchLog]: Rows ordered by id.
    """
    return list(
        session.execute(
            select(DispatchLog)
            .where(DispatchLog.complaint_id == complaint_id)
            .order_by(DispatchLog.id)
        ).scalars()
    )
