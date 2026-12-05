"""The audit table must accept inserts only.

The guard is a PostgreSQL trigger, so these tests hit the real database rather
than a Python helper that could be bypassed by ``session.execute``.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session


@pytest.fixture()
def complaint_id(db_session: Session) -> Iterator[int]:
    """Insert a citizen and one complaint, and return the complaint id."""
    db_session.execute(
        text("INSERT INTO users (phone_hash, role) VALUES (repeat('e', 64), 'citizen')")
    )
    user_id: int = db_session.execute(text("SELECT id FROM users")).scalar_one()
    db_session.execute(
        text(
            "INSERT INTO complaints (user_id, location, category) VALUES "
            "(:user_id, ST_SetSRID(ST_MakePoint(75.92, 14.46), 4326)::geography, 'garbage')"
        ),
        {"user_id": user_id},
    )
    yield db_session.execute(text("SELECT id FROM complaints")).scalar_one()


def _insert_event(session: Session, complaint: int) -> int:
    """Append one audit row and return its id."""
    return session.execute(
        text(
            "INSERT INTO events (complaint_id, event_type, actor_role) "
            "VALUES (:complaint_id, 'created', 'citizen') RETURNING id"
        ),
        {"complaint_id": complaint},
    ).scalar_one()


def test_events_accept_inserts(db_session: Session, complaint_id: int) -> None:
    event_id = _insert_event(db_session, complaint_id)

    payload: dict[str, object] = db_session.execute(
        text("SELECT payload FROM events WHERE id = :id"), {"id": event_id}
    ).scalar_one()
    assert payload == {}


def test_events_cannot_be_updated(db_session: Session, complaint_id: int) -> None:
    event_id = _insert_event(db_session, complaint_id)

    with pytest.raises(DBAPIError, match="append-only"), db_session.begin_nested():
        db_session.execute(
            text("UPDATE events SET event_type = 'status_changed' WHERE id = :id"),
            {"id": event_id},
        )


def test_events_cannot_be_deleted(db_session: Session, complaint_id: int) -> None:
    event_id = _insert_event(db_session, complaint_id)

    with pytest.raises(DBAPIError, match="append-only"), db_session.begin_nested():
        db_session.execute(text("DELETE FROM events WHERE id = :id"), {"id": event_id})


def test_events_cannot_be_truncated(db_session: Session, complaint_id: int) -> None:
    _insert_event(db_session, complaint_id)

    with pytest.raises(DBAPIError, match="append-only"), db_session.begin_nested():
        db_session.execute(text("TRUNCATE events"))


def test_events_of_a_complaint_are_kept_in_order(db_session: Session, complaint_id: int) -> None:
    first = _insert_event(db_session, complaint_id)
    second = _insert_event(db_session, complaint_id)

    ids: list[int] = list(
        db_session.execute(
            text("SELECT id FROM events WHERE complaint_id = :id ORDER BY created_at, id"),
            {"id": complaint_id},
        ).scalars()
    )
    assert ids == [first, second]
