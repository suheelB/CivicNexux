"""Citizen tracking and community reads behind the chunk-10 endpoints.

Three concerns, one module, because they all read the same complaint lifecycle:

* **timeline** - the audit rows for one complaint, in the order they happened, with
  the coordinator's reason when one was recorded;
* **upvote** - "I have this problem too", counted once per citizen, limited per
  hour so one person cannot inflate a pile;
* **ward transparency** - open vs resolved counts and the average hours from
  report to resolution, per ward.

Nothing here invents state: every number is derived from ``complaints``, ``events``
and ``upvotes``, which is what the app shows.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import cast

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.clock import utcnow
from app.community.errors import (
    ComplaintNotOpen,
    OwnComplaint,
    ReopenNotAllowed,
    UpvoteRateLimited,
)
from app.complaints.errors import ComplaintNotFound
from app.complaints.service import OPEN_STATUSES, ComplaintWithPosition, get_visible
from app.core.config import Settings
from app.models.complaint import Complaint
from app.models.enums import ComplaintStatus, EventType
from app.models.event import Event
from app.models.upvote import Upvote
from app.models.user import User
from app.models.ward import Ward
from app.sla.service import reopen_complaint

#: The upvote window, matching the message the app shows.
UPVOTE_WINDOW = timedelta(hours=1)


@dataclass(frozen=True, slots=True)
class UpvoteOutcome:
    """What one support click did.

    Attributes:
        complaint_id: Complaint that was supported.
        affected_count: Its count after the call.
        counted: ``True`` when this call added the citizen's support; ``False`` when
            they had already supported it and nothing changed.
    """

    complaint_id: int
    affected_count: int
    counted: bool


@dataclass(frozen=True, slots=True)
class WardStat:
    """One ward's transparency numbers.

    Attributes:
        code: Stable ward code, for example ``W01``.
        ward_number: Official number, 1-45.
        name_en: Ward name in English.
        name_kn: Ward name in Kannada.
        open_count: Complaints still being worked on.
        resolved_count: Complaints resolved (``closed`` is counted as resolved too).
        avg_resolution_hours: Mean hours from report to the first resolution, or
            ``None`` when the ward has resolved nothing yet.
    """

    code: str
    ward_number: int
    name_en: str
    name_kn: str
    open_count: int
    resolved_count: int
    avg_resolution_hours: float | None


def timeline_for(
    session: Session, viewer: User, complaint_id: int
) -> tuple[ComplaintWithPosition, list[Event]]:
    """Return one complaint and its audit trail, oldest event first.

    Args:
        session: Open session.
        viewer: Owner of the complaint or a staff member; anyone else gets "not
            found" rather than "forbidden".
        complaint_id: Complaint to read.

    Returns:
        tuple: The complaint with its coordinates, and its events.

    Raises:
        ComplaintNotFound: The complaint does not exist or is not visible.
    """
    item = get_visible(session, viewer, complaint_id)
    events = (
        session.execute(
            select(Event)
            .where(Event.complaint_id == complaint_id)
            .order_by(Event.created_at.asc(), Event.id.asc())
        )
        .scalars()
        .all()
    )
    return item, list(events)


def upvote_complaint(
    session: Session,
    settings: Settings,
    citizen: User,
    complaint_id: int,
    *,
    now: datetime | None = None,
) -> UpvoteOutcome:
    """Record "I have this problem too" on an open complaint.

    The click is idempotent: supporting twice returns the current count with
    ``counted=False`` instead of raising, because a retried request is not an
    error. Only new support counts against the hourly limit.

    Args:
        session: Open session; the caller commits.
        settings: Provides ``upvote_max_per_hour``.
        citizen: The signed-in supporter.
        complaint_id: Complaint being supported.
        now: Current UTC time, injected for tests.

    Returns:
        UpvoteOutcome: The new count and whether this call counted.

    Raises:
        ComplaintNotFound: No such complaint, or it is a duplicate the map hides.
        OwnComplaint: The citizen reported it themselves.
        ComplaintNotOpen: The complaint is resolved, closed or rejected.
        UpvoteRateLimited: The citizen supported too many complaints this hour.
    """
    complaint = session.get(Complaint, complaint_id)
    if complaint is None or complaint.status is ComplaintStatus.DUPLICATE:
        raise ComplaintNotFound()
    if complaint.user_id == citizen.id:
        raise OwnComplaint()

    existing = session.execute(
        select(Upvote).where(Upvote.complaint_id == complaint_id, Upvote.user_id == citizen.id)
    ).scalar_one_or_none()
    if existing is not None:
        return UpvoteOutcome(
            complaint_id=complaint.id, affected_count=complaint.affected_count, counted=False
        )

    if complaint.status not in OPEN_STATUSES:
        raise ComplaintNotOpen()

    timestamp = now or utcnow()
    window_start = timestamp - UPVOTE_WINDOW
    recent = (
        session.execute(
            select(Upvote.created_at)
            .where(Upvote.user_id == citizen.id, Upvote.created_at >= window_start)
            .order_by(Upvote.created_at.asc())
        )
        .scalars()
        .all()
    )
    if len(recent) >= settings.upvote_max_per_hour:
        retry_after = int((recent[0] + UPVOTE_WINDOW - timestamp).total_seconds())
        raise UpvoteRateLimited(retry_after_seconds=retry_after)

    session.add(Upvote(complaint_id=complaint.id, user_id=citizen.id, created_at=timestamp))
    complaint.affected_count += 1
    session.flush()
    return UpvoteOutcome(
        complaint_id=complaint.id, affected_count=complaint.affected_count, counted=True
    )


def reopen_for_citizen(
    session: Session,
    settings: Settings,
    citizen: User,
    complaint_id: int,
    reason: str,
) -> Complaint:
    """Reopen the citizen's own resolved complaint with a reason.

    The status machine (chunk 6) owns the clock and the notification: reopening
    restarts the SLA window, clears the warning and escalation stamps and tells the
    citizen the work is open again.

    Args:
        session: Open session; the caller commits what ``reopen_complaint`` flushed.
        settings: SLA defaults for the fresh window.
        citizen: Owner of the complaint.
        complaint_id: Complaint to reopen.
        reason: Why it is reopened; stored in the audit event, 3-500 characters.

    Returns:
        Complaint: The reopened complaint.

    Raises:
        ComplaintNotFound: The complaint does not exist or is not theirs.
        ReopenNotAllowed: It is not resolved, or it was already reopened.
    """
    item = get_visible(session, citizen, complaint_id)
    complaint = item.complaint
    if complaint.status is not ComplaintStatus.RESOLVED:
        raise ReopenNotAllowed()

    event = reopen_complaint(
        session,
        settings,
        complaint,
        actor=citizen,
        reason=reason.strip(),
    )
    if event is None:
        raise ReopenNotAllowed()
    return complaint


def ward_transparency(session: Session) -> list[WardStat]:
    """Return per-ward open/resolved counts and the average resolution time.

    The resolution moment is the ``status_changed`` event that moved the complaint
    to ``resolved``; a later ``closed`` does not move it again. Every ward is
    returned, including a ward with no complaints, so the transparency screen never
    hides a ward by omitting it.

    Args:
        session: Open session.

    Returns:
        list[WardStat]: Wards ordered by ward number.
    """
    wards = session.execute(select(Ward).order_by(Ward.ward_number.asc())).scalars().all()

    counts: dict[int, dict[str, int]] = {}
    for ward_id, status, total in session.execute(
        select(Complaint.ward_id, Complaint.status, func.count(Complaint.id))
        .where(Complaint.ward_id.is_not(None))
        .group_by(Complaint.ward_id, Complaint.status)
    ).all():
        if ward_id is None:  # pragma: no cover - the WHERE clause excludes these
            continue
        bucket = counts.setdefault(ward_id, {"open": 0, "resolved": 0})
        if status in OPEN_STATUSES:
            bucket["open"] += int(total)
        elif status in (ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED):
            bucket["resolved"] += int(total)

    hours = func.extract("epoch", Event.created_at - Complaint.created_at) / 3600.0
    resolution: dict[int, float] = {}
    for resolved_ward_id, average in session.execute(
        select(Complaint.ward_id, func.avg(hours))
        .join(Event, Event.complaint_id == Complaint.id)
        .where(
            Event.event_type == EventType.STATUS_CHANGED,
            Event.to_status == ComplaintStatus.RESOLVED,
        )
        .group_by(Complaint.ward_id)
    ).all():
        if resolved_ward_id is None or average is None:
            continue
        resolution[cast(int, resolved_ward_id)] = float(cast(float, average))

    stats: list[WardStat] = []
    for ward in wards:
        bucket = counts.get(ward.id, {"open": 0, "resolved": 0})
        stats.append(
            WardStat(
                code=ward.code,
                ward_number=ward.ward_number,
                name_en=ward.name_en,
                name_kn=ward.name_kn,
                open_count=bucket["open"],
                resolved_count=bucket["resolved"],
                avg_resolution_hours=round(resolution[ward.id], 1)
                if ward.id in resolution
                else None,
            )
        )
    return stats
