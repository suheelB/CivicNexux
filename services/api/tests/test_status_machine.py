"""Status machine: forwarded -> in_progress -> resolved -> reopened, nothing else."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta

import pytest
from app.auth.clock import utcnow
from app.models.complaint import Complaint
from app.models.enums import ComplaintStatus, EventType, Severity, UserRole
from app.models.user import User
from app.sla.service import reopen_complaint
from app.status.machine import (
    ALLOWED_TRANSITIONS,
    AfterPhotoRequired,
    IllegalStatusTransition,
    can_transition,
    transition_status,
)
from sqlalchemy.orm import Session

from tests.chunk6_helpers import events_for, make_complaint
from tests.conftest import api_test_settings


def status_of(complaint: Complaint) -> ComplaintStatus:
    """Return a complaint's stored status without mypy narrowing the attribute.

    The ORM row is mutated by ``transition_status``; a bare
    ``assert complaint.status is X`` would make mypy assume the attribute keeps
    that literal for the rest of the test, and flag the later, correct checks.
    """
    return complaint.status


def test_the_canonical_chain_is_legal(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, wards[1], status=ComplaintStatus.FORWARDED)
    now = utcnow()

    transition_status(db_session, complaint, ComplaintStatus.IN_PROGRESS, now=now)
    assert status_of(complaint) is ComplaintStatus.IN_PROGRESS

    event = transition_status(
        db_session,
        complaint,
        ComplaintStatus.RESOLVED,
        after_photo_key="complaints/1/after/00.jpg",
        note="Drain rebuilt",
        now=now,
    )
    assert status_of(complaint) is ComplaintStatus.RESOLVED
    assert complaint.after_photo_url == "complaints/1/after/00.jpg"
    assert event is not None
    assert event.from_status is ComplaintStatus.IN_PROGRESS
    assert event.to_status is ComplaintStatus.RESOLVED
    assert event.payload["reason"] == "Drain rebuilt"

    transition_status(db_session, complaint, ComplaintStatus.CLOSED, now=now)
    assert status_of(complaint) is ComplaintStatus.CLOSED


def test_illegal_edges_are_refused(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    pairs = [
        (ComplaintStatus.SUBMITTED, ComplaintStatus.RESOLVED),
        (ComplaintStatus.FORWARDED, ComplaintStatus.REOPENED),
        (ComplaintStatus.IN_PROGRESS, ComplaintStatus.FORWARDED),
        (ComplaintStatus.RESOLVED, ComplaintStatus.IN_PROGRESS),
        (ComplaintStatus.CLOSED, ComplaintStatus.REOPENED),
        (ComplaintStatus.DUPLICATE, ComplaintStatus.AI_VERIFIED),
        (ComplaintStatus.REJECTED, ComplaintStatus.FORWARDED),
    ]
    for current, target in pairs:
        complaint = make_complaint(db_session, citizen, wards[1], status=current)
        with pytest.raises(IllegalStatusTransition) as raised:
            transition_status(
                db_session,
                complaint,
                target,
                after_photo_key="complaints/1/after/00.jpg",
            )
        assert raised.value.from_status is current
        assert raised.value.to_status is target
        assert complaint.status is current


def test_resolving_requires_an_after_photo(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, wards[1], status=ComplaintStatus.FORWARDED)

    with pytest.raises(AfterPhotoRequired):
        transition_status(db_session, complaint, ComplaintStatus.RESOLVED)

    assert complaint.status is ComplaintStatus.FORWARDED
    assert complaint.after_photo_url is None


def test_a_previous_after_photo_is_enough(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(
        db_session,
        citizen,
        wards[1],
        status=ComplaintStatus.FORWARDED,
        after_photo_url="complaints/1/after/00.jpg",
    )

    transition_status(db_session, complaint, ComplaintStatus.RESOLVED)

    assert complaint.status is ComplaintStatus.RESOLVED


def test_a_noop_writes_nothing(db_session: Session, citizen: User, wards: dict[int, int]) -> None:
    complaint = make_complaint(db_session, citizen, wards[1], status=ComplaintStatus.IN_PROGRESS)

    assert transition_status(db_session, complaint, ComplaintStatus.IN_PROGRESS) is None
    assert events_for(db_session, complaint.id) == []


def test_terminal_states_allow_nothing() -> None:
    for terminal in (
        ComplaintStatus.CLOSED,
        ComplaintStatus.DUPLICATE,
        ComplaintStatus.REJECTED,
    ):
        assert ALLOWED_TRANSITIONS[terminal] == frozenset()


def test_can_transition_reports_the_edges() -> None:
    assert can_transition(ComplaintStatus.FORWARDED, ComplaintStatus.RESOLVED)
    assert not can_transition(ComplaintStatus.RESOLVED, ComplaintStatus.IN_PROGRESS)


def test_status_change_event_records_the_actor(
    db_session: Session, citizen_factory: Callable[..., User], wards: dict[int, int]
) -> None:
    engineer = citizen_factory(UserRole.WARD_ENGINEER)
    complaint = make_complaint(
        db_session,
        citizen_factory(),
        wards[1],
        status=ComplaintStatus.FORWARDED,
    )

    transition_status(db_session, complaint, ComplaintStatus.IN_PROGRESS, actor=engineer)

    event = events_for(db_session, complaint.id)[0]
    assert event.event_type is EventType.STATUS_CHANGED
    assert event.actor_id == engineer.id
    assert event.actor_role is UserRole.WARD_ENGINEER


def test_system_transitions_have_no_actor(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, wards[1], status=ComplaintStatus.AI_VERIFIED)

    transition_status(db_session, complaint, ComplaintStatus.FORWARDED)

    event = events_for(db_session, complaint.id)[0]
    assert event.actor_id is None
    assert event.actor_role is None


def test_reopening_gives_a_fresh_deadline(
    db_session: Session, citizen: User, citizen_factory: Callable[..., User], wards: dict[int, int]
) -> None:
    engineer = citizen_factory(UserRole.WARD_ENGINEER)
    now = utcnow()
    complaint = make_complaint(
        db_session,
        citizen,
        wards[1],
        status=ComplaintStatus.RESOLVED,
        severity=Severity.HIGH,
        after_photo_url="complaints/1/after/00.jpg",
        sla_due_at=now - timedelta(days=3),
    )
    complaint.sla_warned_at = now - timedelta(days=5)
    complaint.escalated_at = now - timedelta(days=4)
    db_session.flush()

    event = reopen_complaint(
        db_session,
        api_test_settings(),
        complaint,
        actor=engineer,
        reason="Pothole reappeared",
        now=now,
    )

    assert event is not None
    assert complaint.status is ComplaintStatus.REOPENED
    assert complaint.sla_due_at == now + timedelta(hours=72)
    assert complaint.sla_warned_at is None
    assert complaint.escalated_at is None


def test_reopening_requires_a_resolved_complaint(
    db_session: Session, citizen: User, citizen_factory: Callable[..., User], wards: dict[int, int]
) -> None:
    engineer = citizen_factory(UserRole.WARD_ENGINEER)
    complaint = make_complaint(db_session, citizen, wards[1], status=ComplaintStatus.IN_PROGRESS)

    with pytest.raises(IllegalStatusTransition):
        reopen_complaint(
            db_session,
            api_test_settings(),
            complaint,
            actor=engineer,
            reason="too early",
        )
