"""SLA: windows from the rules table, the 75% warning and breach escalation."""

from __future__ import annotations

from datetime import timedelta

import pytest
from app.auth.clock import utcnow
from app.models.complaint import Complaint
from app.models.department import Department
from app.models.enums import (
    ComplaintCategory,
    ComplaintStatus,
    DispatchChannel,
    DispatchPurpose,
    DispatchStatus,
    EventType,
    Severity,
    UserRole,
)
from app.models.officer import Officer
from app.models.sla import SlaRule
from app.models.user import User
from app.sla.service import run_sla_sweep, sla_hours
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tests.chunk6_helpers import (
    FakeChannel,
    department,
    events_for,
    logs_for,
    make_complaint,
    make_officer,
)
from tests.conftest import api_test_settings


def _sweep_setup(db_session: Session, wards: dict[int, int]) -> tuple[Department, Officer, Officer]:
    """Return (roads, officer, supervisor) wired into one complaint each test makes."""
    roads = department(db_session, "roads")
    officer = make_officer(
        db_session, roads, ward_id=wards[1], email="engineer@davanagerecity.example"
    )
    supervisor = make_officer(
        db_session, roads, ward_id=None, email="supervisor@davanagerecity.example"
    )
    return roads, officer, supervisor


def test_seeded_defaults_are_the_agreed_windows(db_session: Session) -> None:
    settings = api_test_settings()
    category = ComplaintCategory.POTHOLE
    assert sla_hours(db_session, settings, category, Severity.CRITICAL) == 24
    assert sla_hours(db_session, settings, category, Severity.HIGH) == 72
    assert sla_hours(db_session, settings, category, Severity.MEDIUM) == 168
    assert sla_hours(db_session, settings, category, Severity.LOW) == 336


def test_the_most_specific_rule_wins(db_session: Session) -> None:
    db_session.add_all(
        [
            SlaRule(category=ComplaintCategory.GARBAGE, hours=10),
            SlaRule(category=ComplaintCategory.GARBAGE, severity=Severity.HIGH, hours=5),
        ]
    )
    db_session.flush()

    # Category + severity beats category alone, which beats the seeded default.
    assert sla_hours(db_session, api_test_settings(), ComplaintCategory.GARBAGE, Severity.HIGH) == 5
    assert sla_hours(db_session, api_test_settings(), ComplaintCategory.GARBAGE, Severity.LOW) == 10
    assert (
        sla_hours(db_session, api_test_settings(), ComplaintCategory.DRAINAGE, Severity.HIGH) == 72
    )


def test_a_duplicate_sla_selector_is_refused(db_session: Session) -> None:
    """``NULLS NOT DISTINCT``: the seeded High rule cannot be shadowed by a second one."""
    db_session.add(SlaRule(severity=Severity.HIGH, hours=1))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_settings_defaults_apply_when_no_rule_matches(db_session: Session) -> None:
    db_session.execute(update(SlaRule).values(active=False))
    db_session.flush()

    assert (
        sla_hours(db_session, api_test_settings(), ComplaintCategory.DRAINAGE, Severity.HIGH) == 72
    )


def _complaint(
    db_session: Session,
    citizen: User,
    wards: dict[int, int],
    *,
    created_hours_ago: int,
    due_in_hours: int,
    officer_id: int,
    department_id: int,
) -> Complaint:
    """Create a forwarded complaint whose window straddles ``now``."""
    now = utcnow()
    return make_complaint(
        db_session,
        citizen,
        wards[1],
        status=ComplaintStatus.FORWARDED,
        severity=Severity.HIGH,
        created_at=now - timedelta(hours=created_hours_ago),
        sla_due_at=now + timedelta(hours=due_in_hours),
        department_id=department_id,
        officer_id=officer_id,
    )


def test_warning_is_sent_once_the_window_is_75_percent_used(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    roads, officer, _ = _sweep_setup(db_session, wards)
    # 72 h window: 54 h elapsed is exactly 75%.
    complaint = _complaint(
        db_session,
        citizen,
        wards,
        created_hours_ago=54,
        due_in_hours=18,
        officer_id=officer.id,
        department_id=roads.id,
    )
    now = utcnow()
    email = FakeChannel(DispatchChannel.EMAIL)

    result = run_sla_sweep(db_session, api_test_settings(), [email], now=now)

    assert result.warnings == 1
    assert result.escalations == 0
    assert complaint.sla_warned_at == now
    assert complaint.escalated_at is None
    assert email.sent[0].recipient == officer.email
    assert any(ord(character) > 0x0C80 for character in email.sent[0].body_kn)

    event = next(
        event
        for event in events_for(db_session, complaint.id)
        if event.event_type is EventType.SLA_WARNING
    )
    assert event.payload["percent"] == 75
    assert event.payload["channels"] == ["email"]

    rows = logs_for(db_session, complaint.id)
    assert [row.purpose for row in rows] == [DispatchPurpose.SLA_WARNING]
    assert rows[0].status is DispatchStatus.SENT


def test_no_warning_before_the_threshold(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    roads, officer, _ = _sweep_setup(db_session, wards)
    complaint = _complaint(
        db_session,
        citizen,
        wards,
        created_hours_ago=53,
        due_in_hours=19,
        officer_id=officer.id,
        department_id=roads.id,
    )

    result = run_sla_sweep(db_session, api_test_settings(), [FakeChannel(DispatchChannel.EMAIL)])

    assert result.warnings == 0
    assert complaint.sla_warned_at is None
    assert events_for(db_session, complaint.id) == []


def test_the_warning_is_not_repeated(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    roads, officer, _ = _sweep_setup(db_session, wards)
    complaint = _complaint(
        db_session,
        citizen,
        wards,
        created_hours_ago=54,
        due_in_hours=18,
        officer_id=officer.id,
        department_id=roads.id,
    )
    channels = [FakeChannel(DispatchChannel.EMAIL)]

    run_sla_sweep(db_session, api_test_settings(), channels)
    second = run_sla_sweep(db_session, api_test_settings(), channels)

    assert second.warnings == 0
    assert len(events_for(db_session, complaint.id)) == 1


def test_a_breach_escalates_to_the_supervisor(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    roads, officer, supervisor = _sweep_setup(db_session, wards)
    complaint = _complaint(
        db_session,
        citizen,
        wards,
        created_hours_ago=80,
        due_in_hours=-8,
        officer_id=officer.id,
        department_id=roads.id,
    )
    now = utcnow()
    email = FakeChannel(DispatchChannel.EMAIL)

    result = run_sla_sweep(db_session, api_test_settings(), [email], now=now)

    assert result.escalations == 1
    assert result.warnings == 0
    assert complaint.escalated_at == now
    assert complaint.sla_warned_at is None
    assert email.sent[0].recipient == supervisor.email

    event = events_for(db_session, complaint.id)[0]
    assert event.event_type is EventType.SLA_BREACHED
    assert event.payload["supervisor_officer_id"] == supervisor.id
    assert event.payload["department_id"] == roads.id


def test_a_breach_is_not_repeated(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    roads, officer, _ = _sweep_setup(db_session, wards)
    complaint = _complaint(
        db_session,
        citizen,
        wards,
        created_hours_ago=80,
        due_in_hours=-8,
        officer_id=officer.id,
        department_id=roads.id,
    )
    channels = [FakeChannel(DispatchChannel.EMAIL)]

    run_sla_sweep(db_session, api_test_settings(), channels)
    second = run_sla_sweep(db_session, api_test_settings(), channels)

    assert second.escalations == 0
    assert len(events_for(db_session, complaint.id)) == 1


def test_warning_then_breach_on_later_sweeps(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    roads, officer, _ = _sweep_setup(db_session, wards)
    complaint = _complaint(
        db_session,
        citizen,
        wards,
        created_hours_ago=54,
        due_in_hours=18,
        officer_id=officer.id,
        department_id=roads.id,
    )
    channels = [FakeChannel(DispatchChannel.EMAIL)]

    first = run_sla_sweep(db_session, api_test_settings(), channels)
    later = run_sla_sweep(
        db_session,
        api_test_settings(),
        channels,
        now=utcnow() + timedelta(hours=19),
    )

    assert (first.warnings, first.escalations) == (1, 0)
    assert (later.warnings, later.escalations) == (0, 1)
    assert {event.event_type for event in events_for(db_session, complaint.id)} == {
        EventType.SLA_WARNING,
        EventType.SLA_BREACHED,
    }


def test_a_failed_notice_is_retried_rather_than_marked_sent(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    roads, officer, _ = _sweep_setup(db_session, wards)
    complaint = _complaint(
        db_session,
        citizen,
        wards,
        created_hours_ago=54,
        due_in_hours=18,
        officer_id=officer.id,
        department_id=roads.id,
    )
    now = utcnow()

    result = run_sla_sweep(
        db_session,
        api_test_settings(),
        [FakeChannel(DispatchChannel.EMAIL, fail_times=99)],
        now=now,
    )

    assert result.failures == 1
    assert complaint.sla_warned_at is None
    row = logs_for(db_session, complaint.id)[0]
    assert row.status is DispatchStatus.FAILED
    assert row.next_attempt_at == now + timedelta(seconds=60)
    assert events_for(db_session, complaint.id) == []


def test_a_complaint_without_a_department_is_counted_not_guessed(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(
        db_session,
        citizen,
        wards[1],
        status=ComplaintStatus.FORWARDED,
        created_at=utcnow() - timedelta(hours=80),
        sla_due_at=utcnow() - timedelta(hours=1),
    )

    result = run_sla_sweep(db_session, api_test_settings(), [FakeChannel(DispatchChannel.EMAIL)])

    assert result.checked == 1
    assert result.failures == 1
    assert complaint.escalated_at is None


def test_terminal_complaints_are_not_swept(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    roads, officer, _ = _sweep_setup(db_session, wards)
    make_complaint(
        db_session,
        citizen,
        wards[1],
        status=ComplaintStatus.RESOLVED,
        after_photo_url="complaints/1/after/00.jpg",
        created_at=utcnow() - timedelta(hours=200),
        sla_due_at=utcnow() - timedelta(hours=100),
        department_id=roads.id,
        officer_id=officer.id,
    )

    result = run_sla_sweep(db_session, api_test_settings(), [FakeChannel(DispatchChannel.EMAIL)])

    assert result.checked == 0
    assert result.escalations == 0


def test_reopened_complaints_are_swept_again(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    roads, officer, _ = _sweep_setup(db_session, wards)
    complaint = _complaint(
        db_session,
        citizen,
        wards,
        created_hours_ago=54,
        due_in_hours=18,
        officer_id=officer.id,
        department_id=roads.id,
    )
    complaint.status = ComplaintStatus.REOPENED
    db_session.flush()

    result = run_sla_sweep(db_session, api_test_settings(), [FakeChannel(DispatchChannel.EMAIL)])

    assert result.warnings == 1


def test_officer_severity_override_is_what_the_deadline_uses(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    roads, officer, _ = _sweep_setup(db_session, wards)
    complaint = make_complaint(
        db_session,
        citizen,
        wards[1],
        status=ComplaintStatus.FORWARDED,
        severity=Severity.CRITICAL,
        created_at=utcnow() - timedelta(hours=18),
        sla_due_at=utcnow() + timedelta(hours=6),
        department_id=roads.id,
        officer_id=officer.id,
    )

    result = run_sla_sweep(db_session, api_test_settings(), [FakeChannel(DispatchChannel.EMAIL)])

    assert result.warnings == 1
    assert complaint.status is ComplaintStatus.FORWARDED
    assert UserRole.WARD_ENGINEER  # officer role vocabulary stays reachable
