"""Dispatch: routing, bilingual composition, channel logging, retry and backoff."""

from __future__ import annotations

from datetime import timedelta

from app.auth.clock import utcnow
from app.core.config import Settings
from app.dispatch.service import (
    dispatch_complaint,
    due_dispatch_retries,
    retry_due_dispatches,
)
from app.models.department import Department
from app.models.enums import (
    ComplaintCategory,
    ComplaintStatus,
    DispatchChannel,
    DispatchPurpose,
    DispatchStatus,
    EventType,
    Severity,
)
from app.models.routing import RoutingRule
from app.models.user import User
from sqlalchemy import update
from sqlalchemy.orm import Session

from tests.chunk6_helpers import (
    FakeChannel,
    department,
    events_for,
    logs_for,
    make_complaint,
    make_officer,
    make_rule,
)
from tests.conftest import api_test_settings


def _roads_with_whatsapp(db_session: Session) -> Department:
    """Return the roads department with a WhatsApp number configured."""
    roads = department(db_session, "roads")
    roads.contact_whatsapp = "+918192000001"
    db_session.flush()
    return roads


def test_dispatch_sends_both_channels_and_forwards(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    roads = _roads_with_whatsapp(db_session)
    officer = make_officer(db_session, roads, whatsapp="+918192000002")
    make_rule(
        db_session,
        category=ComplaintCategory.POTHOLE,
        ward_id=wards[1],
        department_id=roads.id,
        officer_id=officer.id,
    )
    complaint = make_complaint(db_session, citizen, wards[1], severity=Severity.HIGH)

    email = FakeChannel(DispatchChannel.EMAIL)
    whatsapp = FakeChannel(DispatchChannel.WHATSAPP)
    now = utcnow()
    outcome = dispatch_complaint(
        db_session, api_test_settings(), complaint, [email, whatsapp], now=now
    )

    assert outcome.dispatched is True
    assert outcome.reason == "sent"
    assert complaint.status is ComplaintStatus.FORWARDED
    assert complaint.department_id == roads.id
    assert complaint.officer_id == officer.id
    assert complaint.sla_due_at == now + timedelta(hours=72)
    assert len(email.sent) == 1 and len(whatsapp.sent) == 1

    message = email.sent[0]
    assert message.recipient == roads.contact_email
    assert "14.46100, 75.91850" in message.body_en
    assert "google.com/maps" in message.body_en
    assert "W01" in message.body_en
    assert any(ord(character) > 0x0C80 for character in message.body_kn)

    kinds = {event.event_type for event in events_for(db_session, complaint.id)}
    assert {EventType.ROUTED, EventType.STATUS_CHANGED, EventType.DISPATCHED} <= kinds

    rows = logs_for(db_session, complaint.id)
    assert [row.channel for row in rows] == [DispatchChannel.EMAIL, DispatchChannel.WHATSAPP]
    assert all(row.status is DispatchStatus.SENT for row in rows)
    assert all(row.purpose is DispatchPurpose.DISPATCH for row in rows)
    assert all(row.sent_at == now for row in rows)


def test_dispatch_skips_a_channel_without_an_address(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    department(db_session, "roads")  # the seeded contact has no WhatsApp number
    complaint = make_complaint(db_session, citizen, wards[1])
    email = FakeChannel(DispatchChannel.EMAIL)
    whatsapp = FakeChannel(DispatchChannel.WHATSAPP)

    outcome = dispatch_complaint(db_session, api_test_settings(), complaint, [email, whatsapp])

    assert outcome.dispatched is True
    assert len(email.sent) == 1
    assert whatsapp.calls == []
    rows = logs_for(db_session, complaint.id)
    assert [row.channel for row in rows] == [DispatchChannel.EMAIL]


def test_failed_dispatch_keeps_the_status_and_schedules_a_retry(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    roads = _roads_with_whatsapp(db_session)
    complaint = make_complaint(db_session, citizen, wards[1])
    now = utcnow()
    email = FakeChannel(DispatchChannel.EMAIL, fail_times=99)
    whatsapp = FakeChannel(DispatchChannel.WHATSAPP, fail_times=99)

    outcome = dispatch_complaint(
        db_session, api_test_settings(), complaint, [email, whatsapp], now=now
    )

    assert outcome.dispatched is False
    assert outcome.reason == "all_channels_failed"
    assert complaint.status is ComplaintStatus.AI_VERIFIED
    assert complaint.sla_due_at is None
    assert complaint.department_id is None

    rows = logs_for(db_session, complaint.id)
    assert all(row.status is DispatchStatus.FAILED for row in rows)
    assert all(row.next_attempt_at == now + timedelta(seconds=60) for row in rows)
    assert {event.event_type for event in events_for(db_session, complaint.id)} == {
        EventType.DISPATCH_FAILED
    }
    assert roads.id  # the department was still chosen


def test_backoff_controls_when_a_retry_happens(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, wards[1])
    now = utcnow()
    dispatch_complaint(
        db_session,
        api_test_settings(),
        complaint,
        [FakeChannel(DispatchChannel.EMAIL, fail_times=99)],
        now=now,
    )

    assert (
        due_dispatch_retries(db_session, api_test_settings(), now=now + timedelta(seconds=59)) == []
    )
    assert due_dispatch_retries(
        db_session, api_test_settings(), now=now + timedelta(seconds=61)
    ) == [complaint.id]

    working = FakeChannel(DispatchChannel.EMAIL)
    outcomes = retry_due_dispatches(
        db_session,
        api_test_settings(),
        lambda: [working],
        now=now + timedelta(seconds=61),
    )

    assert len(outcomes) == 1 and outcomes[0].dispatched is True
    assert complaint.status is ComplaintStatus.FORWARDED
    rows = logs_for(db_session, complaint.id)
    assert [(row.attempt, row.status) for row in rows] == [
        (1, DispatchStatus.FAILED),
        (2, DispatchStatus.SENT),
    ]


def test_attempts_stop_at_the_cap(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    settings = Settings(**api_test_settings().model_dump() | {"dispatch_max_attempts": 2})
    complaint = make_complaint(db_session, citizen, wards[1])
    now = utcnow()

    dispatch_complaint(
        db_session,
        settings,
        complaint,
        [FakeChannel(DispatchChannel.EMAIL, fail_times=99)],
        now=now,
    )
    first = logs_for(db_session, complaint.id)[0]
    assert first.next_attempt_at == now + timedelta(seconds=60)

    dispatch_complaint(
        db_session,
        settings,
        complaint,
        [FakeChannel(DispatchChannel.EMAIL, fail_times=99)],
        now=now + timedelta(seconds=61),
    )
    second = logs_for(db_session, complaint.id)[1]
    assert second.attempt == 2
    assert second.next_attempt_at is None
    assert due_dispatch_retries(db_session, settings, now=now + timedelta(days=1)) == []


def test_a_dispatched_complaint_is_not_sent_twice(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, wards[1])
    email = FakeChannel(DispatchChannel.EMAIL)
    dispatch_complaint(db_session, api_test_settings(), complaint, [email])

    second = dispatch_complaint(db_session, api_test_settings(), complaint, [email])

    assert second.reason == "already_dispatched"
    assert len(email.sent) == 1
    assert len(logs_for(db_session, complaint.id)) == 1


def test_terminal_statuses_are_never_dispatched(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(
        db_session,
        citizen,
        wards[1],
        status=ComplaintStatus.RESOLVED,
        after_photo_url="complaints/1/after/00.jpg",
    )
    email = FakeChannel(DispatchChannel.EMAIL)

    outcome = dispatch_complaint(db_session, api_test_settings(), complaint, [email])

    assert outcome.reason == "not_dispatchable"
    assert email.calls == []


def test_no_route_is_recorded_as_a_failure(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    db_session.execute(update(RoutingRule).values(active=False))
    db_session.flush()
    complaint = make_complaint(db_session, citizen, wards[1], category=ComplaintCategory.OTHER)
    email = FakeChannel(DispatchChannel.EMAIL)

    outcome = dispatch_complaint(db_session, api_test_settings(), complaint, [email])

    assert outcome.reason == "no_route"
    assert email.calls == []
    event = events_for(db_session, complaint.id)[0]
    assert event.event_type is EventType.DISPATCH_FAILED
    assert event.payload["reason"] == "no_route"


def test_a_missing_ward_is_reported_not_guessed(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, None)
    email = FakeChannel(DispatchChannel.EMAIL)

    outcome = dispatch_complaint(db_session, api_test_settings(), complaint, [email])

    assert outcome.reason == "ward_missing"
    assert email.calls == []


def test_a_category_without_a_letter_gets_a_fact_only_notice(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    """``water_logging`` has no letter template, so no category sentence is invented."""
    complaint = make_complaint(
        db_session, citizen, wards[1], category=ComplaintCategory.WATER_LOGGING
    )
    email = FakeChannel(DispatchChannel.EMAIL)

    outcome = dispatch_complaint(db_session, api_test_settings(), complaint, [email])

    assert outcome.dispatched is True
    message = email.sent[0]
    assert "14.46100, 75.91850" in message.body_en
    assert any(ord(character) > 0x0C80 for character in message.body_kn)
    event = next(
        event
        for event in events_for(db_session, complaint.id)
        if event.event_type is EventType.DISPATCHED
    )
    assert event.payload["used_template"] is False


def test_dispatch_stamps_the_sla_from_the_rules_table(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    from app.models.sla import SlaRule

    db_session.add(SlaRule(category=ComplaintCategory.POTHOLE, severity=Severity.HIGH, hours=12))
    db_session.flush()
    complaint = make_complaint(db_session, citizen, wards[1], severity=Severity.HIGH)
    now = utcnow()

    dispatch_complaint(
        db_session,
        api_test_settings(),
        complaint,
        [FakeChannel(DispatchChannel.EMAIL)],
        now=now,
    )

    assert complaint.sla_due_at == now + timedelta(hours=12)
