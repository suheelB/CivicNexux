"""The complaint status machine.

Chunk 6 runs a complaint through ``forwarded -> in_progress -> resolved ->
reopened``. ``submitted`` and ``ai_verified`` come before it (chunks 3 and 5), and
``closed``/``duplicate``/``rejected`` are terminal. Two older values, ``dispatched``
and ``acknowledged``, are still accepted as entry points because rows may exist from
before this chunk, but nothing writes them now.

Two rules are enforced here rather than in a route, so every caller - a future admin
endpoint, the SLA service, a script - gets the same answer:

* an unknown edge raises :class:`IllegalStatusTransition`;
* resolving without an "after" photo raises :class:`AfterPhotoRequired`.

Every accepted change appends one ``status_changed`` row to ``events``; the table
itself refuses updates and deletes.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.auth.clock import utcnow
from app.models.complaint import Complaint
from app.models.enums import ComplaintStatus, EventType
from app.models.event import Event
from app.models.user import User

#: Edges the platform allows. Any pair not listed is rejected.
ALLOWED_TRANSITIONS: dict[ComplaintStatus, frozenset[ComplaintStatus]] = {
    ComplaintStatus.SUBMITTED: frozenset(
        {
            ComplaintStatus.AI_VERIFIED,
            ComplaintStatus.FORWARDED,
            ComplaintStatus.DUPLICATE,
            ComplaintStatus.REJECTED,
        }
    ),
    ComplaintStatus.AI_VERIFIED: frozenset(
        {ComplaintStatus.FORWARDED, ComplaintStatus.DUPLICATE, ComplaintStatus.REJECTED}
    ),
    ComplaintStatus.FORWARDED: frozenset(
        {ComplaintStatus.IN_PROGRESS, ComplaintStatus.RESOLVED, ComplaintStatus.REJECTED}
    ),
    ComplaintStatus.IN_PROGRESS: frozenset({ComplaintStatus.RESOLVED}),
    ComplaintStatus.RESOLVED: frozenset({ComplaintStatus.REOPENED, ComplaintStatus.CLOSED}),
    ComplaintStatus.REOPENED: frozenset({ComplaintStatus.IN_PROGRESS, ComplaintStatus.RESOLVED}),
    # Legacy edges from the chunk-2 vocabulary.
    ComplaintStatus.DISPATCHED: frozenset(
        {
            ComplaintStatus.ACKNOWLEDGED,
            ComplaintStatus.FORWARDED,
            ComplaintStatus.IN_PROGRESS,
        }
    ),
    ComplaintStatus.ACKNOWLEDGED: frozenset(
        {ComplaintStatus.IN_PROGRESS, ComplaintStatus.RESOLVED}
    ),
    ComplaintStatus.CLOSED: frozenset(),
    ComplaintStatus.DUPLICATE: frozenset(),
    ComplaintStatus.REJECTED: frozenset(),
}


class IllegalStatusTransition(ValueError):
    """Raised when a caller asks for an edge the machine does not allow.

    Attributes:
        from_status: Status the complaint is in.
        to_status: Status the caller asked for.
    """

    code = "illegal_transition"

    def __init__(self, from_status: ComplaintStatus, to_status: ComplaintStatus) -> None:
        """Record the refused edge.

        Args:
            from_status: Current status.
            to_status: Requested status.
        """
        self.from_status = from_status
        self.to_status = to_status
        allowed = ", ".join(sorted(value.value for value in ALLOWED_TRANSITIONS[from_status]))
        super().__init__(
            f"cannot move complaint from {from_status.value!r} to {to_status.value!r}; "
            f"allowed: {allowed or 'nothing (terminal state)'}"
        )


class AfterPhotoRequired(ValueError):
    """Raised when a complaint is resolved without the proof photo."""

    code = "after_photo_required"

    def __init__(self) -> None:
        """Explain what the caller must supply."""
        super().__init__(
            "resolving a complaint requires an after photo; upload it and pass after_photo_key"
        )


def can_transition(current: ComplaintStatus, target: ComplaintStatus) -> bool:
    """Return whether ``current -> target`` is a legal edge.

    Args:
        current: Status the complaint is in.
        target: Status the caller wants.

    Returns:
        bool: ``True`` when the edge is allowed.
    """
    return target in ALLOWED_TRANSITIONS[current]


def transition_status(
    session: Session,
    complaint: Complaint,
    target: ComplaintStatus,
    *,
    actor: User | None = None,
    after_photo_key: str | None = None,
    note: str | None = None,
    now: datetime | None = None,
) -> Event | None:
    """Move ``complaint`` to ``target`` and append the audit row.

    A no-op (``target`` equals the current status) writes nothing and returns
    ``None``, so a retried dispatch or a repeated sweep cannot fabricate events.

    Args:
        session: Open session; the row is added and flushed, not committed.
        complaint: Complaint being changed.
        target: New status.
        actor: Staff member or citizen acting; ``None`` for the system (beat, worker).
        after_photo_key: Object key of the "after" photo. Required when ``target`` is
            ``resolved`` unless the complaint already has one.
        note: Free-text reason stored in the event payload.
        now: Current UTC time, injected for tests.

    Returns:
        Event | None: The ``status_changed`` event, or ``None`` for a no-op.

    Raises:
        IllegalStatusTransition: The edge is not allowed.
        AfterPhotoRequired: Resolving with no after photo on record.
    """
    timestamp = now or utcnow()
    current = complaint.status
    if target == current:
        return None
    if not can_transition(current, target):
        raise IllegalStatusTransition(current, target)

    if after_photo_key is not None:
        complaint.after_photo_url = after_photo_key
    if target == ComplaintStatus.RESOLVED and not complaint.after_photo_url:
        raise AfterPhotoRequired()

    complaint.status = target
    payload: dict[str, object] = {}
    if note:
        payload["reason"] = note
    if after_photo_key is not None:
        payload["after_photo_key"] = after_photo_key

    event = Event(
        complaint_id=complaint.id,
        event_type=EventType.STATUS_CHANGED,
        actor_id=actor.id if actor else None,
        actor_role=actor.role if actor else None,
        from_status=current,
        to_status=target,
        payload=payload,
        created_at=timestamp,
    )
    session.add(event)
    session.flush()
    return event
