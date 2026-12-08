"""Citizen tracking: timeline, "me too" upvotes, reopen, and ward transparency.

The timeline is a straight read of the append-only ``events`` table, so what the App
shows and what the audit holds cannot drift: the route adds no event of its own. A
reopen is written through the chunk-6 status machine, which is why it also restarts
the SLA clock and notifies the citizen.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.api.deps import CurrentUser, DbSession, MediaStorageDep, SettingsDep

# The complaint route owns the one place that signs photos and builds a ward brief;
# reusing it keeps a reopened complaint's body identical to a plain read.
from app.api.routes.complaints import _to_out, _ward_briefs
from app.api.schemas.community import (
    ComplaintTimelineOut,
    ReopenIn,
    TimelineEventOut,
    UpvoteOut,
    WardStatsListOut,
    WardStatsOut,
)
from app.api.schemas.complaint import ComplaintOut
from app.community.errors import CommunityProblem, UpvoteRateLimited
from app.community.service import (
    reopen_for_citizen,
    timeline_for,
    upvote_complaint,
    ward_transparency,
)
from app.complaints.errors import ComplaintProblem
from app.complaints.service import ComplaintWithPosition, get_visible
from app.models.event import Event

router = APIRouter(prefix="/complaints", tags=["community"])
wards_router = APIRouter(prefix="/public", tags=["public"])


def _event_note(event: Event) -> str | None:
    """Return the human reason recorded with an event, when there is one."""
    reason = event.payload.get("reason") if isinstance(event.payload, dict) else None
    return reason if isinstance(reason, str) and reason.strip() else None


@router.get("/{complaint_id}/timeline", response_model=ComplaintTimelineOut)
def complaint_timeline(
    complaint_id: int,
    session: DbSession,
    storage: MediaStorageDep,
    viewer: CurrentUser,
) -> ComplaintTimelineOut:
    """Return one complaint and every event recorded against it.

    Citizens may read their own complaint; staff may read any. The before photos and
    the after photo are signed URLs, like ``GET /complaints/{id}``.
    """
    try:
        item, events = timeline_for(session, viewer, complaint_id)
    except ComplaintProblem as problem:
        raise HTTPException(status_code=problem.status_code, detail=problem.detail()) from problem

    complaint = item.complaint
    return ComplaintTimelineOut(
        complaint_id=complaint.id,
        category=complaint.category,
        status=complaint.status,
        affected_count=complaint.affected_count,
        before_photo_urls=[
            url for key in complaint.photo_urls if (url := storage.presigned_url(key)) is not None
        ],
        after_photo_url=(
            storage.presigned_url(complaint.after_photo_url) if complaint.after_photo_url else None
        ),
        created_at=complaint.created_at,
        items=[
            TimelineEventOut(
                id=event.id,
                event_type=event.event_type,
                from_status=event.from_status,
                to_status=event.to_status,
                actor_role=event.actor_role,
                note=_event_note(event),
                created_at=event.created_at,
            )
            for event in events
        ],
    )


@router.post("/{complaint_id}/upvote", response_model=UpvoteOut)
def upvote(
    complaint_id: int,
    session: DbSession,
    settings: SettingsDep,
    citizen: CurrentUser,
) -> UpvoteOut:
    """Say "I have this problem too" on an open complaint the citizen did not file.

    Supporting the same complaint twice is a 200 with ``counted: false``: a retried
    request is not an error. A citizen who has supported
    ``UPVOTE_MAX_PER_HOUR`` complaints in the last hour gets 429 with
    ``Retry-After``.
    """
    try:
        outcome = upvote_complaint(session, settings, citizen, complaint_id)
    except CommunityProblem as problem:
        headers = (
            {"Retry-After": str(problem.retry_after_seconds)}
            if isinstance(problem, UpvoteRateLimited)
            else None
        )
        raise HTTPException(
            status_code=problem.status_code, detail=problem.detail(), headers=headers
        ) from problem
    except ComplaintProblem as problem:
        raise HTTPException(status_code=problem.status_code, detail=problem.detail()) from problem

    session.commit()
    return UpvoteOut(
        complaint_id=outcome.complaint_id,
        affected_count=outcome.affected_count,
        counted=outcome.counted,
    )


@router.post("/{complaint_id}/reopen", response_model=ComplaintOut)
def reopen_complaint(
    complaint_id: int,
    payload: ReopenIn,
    session: DbSession,
    settings: SettingsDep,
    storage: MediaStorageDep,
    citizen: CurrentUser,
) -> ComplaintOut:
    """Reopen the caller's own resolved complaint with a reason.

    Only the owner may call this (staff have ``POST /admin/complaints/{id}/status``).
    The complaint must be ``resolved``; the status machine restarts the SLA window
    and notifies the citizen.
    """
    try:
        reopen_for_citizen(session, settings, citizen, complaint_id, payload.reason)
    except CommunityProblem as problem:
        raise HTTPException(status_code=problem.status_code, detail=problem.detail()) from problem
    except ComplaintProblem as problem:
        raise HTTPException(status_code=problem.status_code, detail=problem.detail()) from problem

    session.commit()
    item: ComplaintWithPosition = get_visible(session, citizen, complaint_id)
    return _to_out(item, _ward_briefs(session, [item]), storage)


@wards_router.get("/wards", response_model=WardStatsListOut)
def wards_transparency(session: DbSession) -> WardStatsListOut:
    """Return open vs resolved counts and average resolution time for every ward.

    Public and anonymous: the screen exists so residents can compare wards, and it
    carries no complaint ids, photos or coordinates.
    """
    return WardStatsListOut(
        items=[
            WardStatsOut(
                code=stat.code,
                ward_number=stat.ward_number,
                name_en=stat.name_en,
                name_kn=stat.name_kn,
                open_count=stat.open_count,
                resolved_count=stat.resolved_count,
                avg_resolution_hours=stat.avg_resolution_hours,
            )
            for stat in ward_transparency(session)
        ]
    )
