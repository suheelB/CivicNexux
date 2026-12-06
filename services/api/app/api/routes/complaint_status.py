"""Staff status changes, and the citizen notification each one triggers.

Chunk 6 built the status machine and the reopen clock but no endpoint to drive
them, so ``in_progress``, ``resolved`` and ``reopened`` could only be reached by a
script. Chunk 7 needs those moments to notify the citizen, so this module is the
smallest surface that produces them:

* any staff role may move a complaint along the machine's allowed edges;
* ``resolved`` requires the after photo, exactly as the machine demands, and the
  citizen's message carries a signed link to it;
* ``reopened`` goes through ``reopen_complaint`` so the SLA clock restarts and the
  previous warning/escalation stamps are cleared;
* refused edges answer **409** with the machine's stable code, never a 200 that
  quietly did nothing.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import DbSession, MediaStorageDep, SettingsDep, require_staff
from app.models.complaint import Complaint
from app.models.enums import ComplaintStatus
from app.models.user import User
from app.notifications.service import notify_status_change
from app.sla.service import reopen_complaint
from app.status.machine import AfterPhotoRequired, IllegalStatusTransition, transition_status

router = APIRouter(prefix="/admin/complaints", tags=["admin"])

StaffUser = Annotated[User, Depends(require_staff())]


class StatusChangeIn(BaseModel):
    """A requested status change.

    Attributes:
        status: Target status; it must be a legal edge from the current one.
        note: Optional reason, stored in the audit event.
        after_photo_key: Object key of the proof photo, required to resolve unless
            the complaint already has one.
    """

    status: ComplaintStatus
    note: str | None = Field(default=None, max_length=500)
    after_photo_key: str | None = Field(default=None, max_length=512)


class StatusChangeOut(BaseModel):
    """What the change did.

    Attributes:
        complaint_id: Complaint that was touched.
        status: Its status after the call.
        changed: ``False`` when it was already in the requested status.
        notified: Whether the citizen was sent a notification.
    """

    complaint_id: int
    status: ComplaintStatus
    changed: bool
    notified: bool


def _conflict(code: str, message: str) -> HTTPException:
    """Return a 409 carrying a stable machine-readable code.

    Args:
        code: ``illegal_transition``, ``after_photo_required``, ...
        message: Human-readable explanation for the dashboard log.

    Returns:
        HTTPException: The response to raise.
    """
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT, detail={"code": code, "message": message}
    )


@router.post("/{complaint_id}/status", response_model=StatusChangeOut)
def change_complaint_status(
    complaint_id: int,
    payload: StatusChangeIn,
    session: DbSession,
    settings: SettingsDep,
    storage: MediaStorageDep,
    staff: StaffUser,
) -> StatusChangeOut:
    """Move a complaint to a new status and notify its owner.

    Raises:
        HTTPException: 404 when the complaint does not exist; 409 when the edge is
            not allowed, the after photo is missing, or the complaint is already in
            the requested status.
    """
    complaint = session.get(Complaint, complaint_id)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail={"code": "complaint_not_found"}
        )

    if payload.status is ComplaintStatus.REOPENED:
        try:
            event = reopen_complaint(
                session,
                settings,
                complaint,
                actor=staff,
                reason=payload.note or "reopened by staff",
            )
        except IllegalStatusTransition as exc:
            raise _conflict(exc.code, str(exc)) from exc
        if event is None:
            raise _conflict("already_reopened", "the complaint is already reopened")
        session.commit()
        # reopen_complaint sends the citizen's message itself, after restarting the
        # clock, so nothing is sent twice here.
        return StatusChangeOut(
            complaint_id=complaint.id,
            status=complaint.status,
            changed=True,
            notified=settings.notifications_enabled,
        )

    try:
        event = transition_status(
            session,
            complaint,
            payload.status,
            actor=staff,
            after_photo_key=payload.after_photo_key,
            note=payload.note,
            now=None,
        )
    except IllegalStatusTransition as exc:
        raise _conflict(exc.code, str(exc)) from exc
    except AfterPhotoRequired as exc:
        raise _conflict(exc.code, str(exc)) from exc

    if event is None:
        raise _conflict("already_in_status", f"the complaint is already {payload.status.value!r}")

    session.commit()
    after_photo_url = (
        storage.presigned_url(complaint.after_photo_url)
        if complaint.status is ComplaintStatus.RESOLVED and complaint.after_photo_url
        else None
    )
    outcome = notify_status_change(
        session,
        settings,
        complaint,
        complaint.status,
        after_photo_url=after_photo_url,
    )
    return StatusChangeOut(
        complaint_id=complaint.id,
        status=complaint.status,
        changed=True,
        notified=outcome is not None,
    )
