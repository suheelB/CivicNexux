"""Complaint routes: create, list mine, read one, and the public map.

``POST /complaints`` is multipart because photos, an optional voice note and a few
short fields arrive together from a phone. Everything else is JSON.

Errors raised by the service carry both languages (see
:mod:`app.complaints.errors`); this module only maps them onto HTTP.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status

from app.api.deps import AnalyticsQueueDep, CurrentUser, DbSession, MediaStorageDep, SettingsDep
from app.api.schemas.complaint import (
    ComplaintOut,
    PublicComplaintListOut,
    PublicComplaintOut,
    WardBrief,
)
from app.complaints.errors import ComplaintProblem
from app.complaints.service import (
    ComplaintSubmission,
    ComplaintWithPosition,
    MediaUpload,
    create_complaint,
    get_visible,
    list_for_citizen,
    list_public,
    wards_by_id,
)
from app.complaints.storage import MediaStorage
from app.models.enums import ComplaintCategory
from app.models.ward import Ward

router = APIRouter(prefix="/complaints", tags=["complaints"])
public_router = APIRouter(prefix="/public", tags=["public"])

PUBLIC_COORDINATE_PRECISION = 3


def _ward_briefs(session: DbSession, items: list[ComplaintWithPosition]) -> dict[int, Ward]:
    """Load the wards needed for a page, skipping the query when there are none."""
    return wards_by_id(
        session, {item.complaint.ward_id for item in items if item.complaint.ward_id}
    )


def _to_out(
    item: ComplaintWithPosition, wards: dict[int, Ward], storage: MediaStorage
) -> ComplaintOut:
    """Build the response model for one complaint, signing its photo URLs."""
    complaint = item.complaint
    ward = wards.get(complaint.ward_id) if complaint.ward_id else None
    return ComplaintOut(
        id=complaint.id,
        client_id=complaint.client_id,
        category=complaint.category,
        status=complaint.status,
        severity=complaint.severity,
        ai_score=complaint.ai_score,
        ai_severity=complaint.ai_severity,
        ai_reason=complaint.ai_reason,
        latitude=round(item.latitude, 6),
        longitude=round(item.longitude, 6),
        accuracy_m=complaint.accuracy_m,
        ward=WardBrief.model_validate(ward) if ward is not None else None,
        duplicate_of=complaint.duplicate_of,
        affected_count=complaint.affected_count,
        text_note=complaint.text_note,
        voice_note_url=(
            storage.presigned_url(complaint.voice_note_url) if complaint.voice_note_url else None
        ),
        photo_urls=[
            url for key in complaint.photo_urls if (url := storage.presigned_url(key)) is not None
        ],
        created_at=complaint.created_at,
        updated_at=complaint.updated_at,
    )


def _http_error(problem: ComplaintProblem) -> HTTPException:
    """Convert a bilingual service problem into an ``HTTPException``."""
    return HTTPException(status_code=problem.status_code, detail=problem.detail())


def _upload_bytes(upload: UploadFile, *, max_bytes: int) -> MediaUpload:
    """Read at most ``max_bytes + 1`` from an upload, so oversized files stay cheap.

    Args:
        upload: The multipart file.
        max_bytes: The largest accepted size; one byte over is enough to reject.

    Returns:
        MediaUpload: Bytes and declared content type. Oversized content is passed
        through so the photo module can report the size problem in both languages.
    """
    data = upload.file.read(max_bytes + 1)
    return MediaUpload(data=data, content_type=upload.content_type)


@router.post("", response_model=ComplaintOut, status_code=status.HTTP_201_CREATED)
def submit_complaint(
    session: DbSession,
    settings: SettingsDep,
    storage: MediaStorageDep,
    queue: AnalyticsQueueDep,
    citizen: CurrentUser,
    category: Annotated[ComplaintCategory, Form(description="Category picked by the citizen.")],
    latitude: Annotated[float, Form(ge=-90, le=90, description="WGS84 latitude.")],
    longitude: Annotated[float, Form(ge=-180, le=180, description="WGS84 longitude.")],
    response: Response,
    # Optional in the signature so a submission with no photo gets the bilingual
    # "a complaint needs at least one photo" message instead of a 422 from FastAPI.
    photos: Annotated[list[UploadFile] | None, File(description="One to three photos.")] = None,
    accuracy_m: Annotated[float | None, Form(ge=0, description="Device accuracy, metres.")] = None,
    client_id: Annotated[
        str | None,
        Form(max_length=64, description="Idempotency key generated once per complaint."),
    ] = None,
    text: Annotated[str | None, Form(max_length=1000, description="Optional description.")] = None,
    voice_note: Annotated[UploadFile | None, File(description="Optional audio note.")] = None,
) -> ComplaintOut:
    """File a complaint: geofence check, photos, duplicate merge, AI job.

    Returns 201 with the new complaint, or 200 with the existing one when
    ``client_id`` was already used by this citizen.
    """
    submission = ComplaintSubmission(
        latitude=latitude,
        longitude=longitude,
        accuracy_m=accuracy_m,
        category=category,
        client_id=(client_id.strip() if client_id and client_id.strip() else None),
        text_note=(text.strip() if text and text.strip() else None),
        photos=tuple(
            _upload_bytes(photo, max_bytes=settings.max_photo_bytes) for photo in photos or []
        ),
        voice_note=(
            _upload_bytes(voice_note, max_bytes=settings.max_voice_note_bytes)
            if voice_note is not None
            else None
        ),
    )

    try:
        complaint, replayed = create_complaint(
            session, settings, citizen, submission, storage, queue
        )
    except ComplaintProblem as problem:
        raise _http_error(problem) from problem

    if replayed:
        response.status_code = status.HTTP_200_OK

    items = [ComplaintWithPosition(complaint=complaint, latitude=latitude, longitude=longitude)]
    return _to_out(items[0], _ward_briefs(session, items), storage)


@router.get("/mine", response_model=list[ComplaintOut])
def my_complaints(
    session: DbSession,
    storage: MediaStorageDep,
    citizen: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ComplaintOut]:
    """List the caller's own complaints, newest first."""
    items = list_for_citizen(session, citizen, limit=limit, offset=offset)
    wards = _ward_briefs(session, items)
    return [_to_out(item, wards, storage) for item in items]


@router.get("/{complaint_id}", response_model=ComplaintOut)
def read_complaint(
    complaint_id: int,
    session: DbSession,
    storage: MediaStorageDep,
    viewer: CurrentUser,
) -> ComplaintOut:
    """Return one complaint to its owner or to any staff member."""
    try:
        item = get_visible(session, viewer, complaint_id)
    except ComplaintProblem as problem:
        raise _http_error(problem) from problem
    return _to_out(item, _ward_briefs(session, [item]), storage)


@public_router.get("/complaints", response_model=PublicComplaintListOut)
def public_complaints(
    session: DbSession,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    ward: Annotated[str | None, Query(max_length=8)] = None,
    category: ComplaintCategory | None = None,
    near_lat: Annotated[
        float | None, Query(ge=-90, le=90, description="Centre latitude for the near-me map.")
    ] = None,
    near_lon: Annotated[
        float | None, Query(ge=-180, le=180, description="Centre longitude for the near-me map.")
    ] = None,
    radius_m: Annotated[
        float | None, Query(gt=0, le=5000, description="Radius around that centre, metres.")
    ] = None,
    open_only: Annotated[
        bool, Query(description="Keep only complaints that still need work.")
    ] = False,
) -> PublicComplaintListOut:
    """List complaints for the anonymous public map: no photos, no PII, coarse pins.

    ``near_lat``/``near_lon``/``radius_m`` narrow the map to what is around the
    citizen; passing only some of them is a validation error rather than a silently
    unbounded list.
    """
    if (near_lat is None) != (near_lon is None) or (near_lat is None) != (radius_m is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "code": "invalid_near",
                "message": "near_lat, near_lon and radius_m go together",
            },
        )

    items = list_public(
        session,
        limit=limit,
        offset=offset,
        ward_code=ward,
        category=category,
        near_latitude=near_lat,
        near_longitude=near_lon,
        radius_m=radius_m,
        open_only=open_only,
    )
    wards = _ward_briefs(session, items)
    return PublicComplaintListOut(
        items=[
            PublicComplaintOut(
                id=item.complaint.id,
                category=item.complaint.category,
                status=item.complaint.status,
                severity=item.complaint.severity,
                ward=(
                    WardBrief.model_validate(wards[item.complaint.ward_id])
                    if item.complaint.ward_id and item.complaint.ward_id in wards
                    else None
                ),
                latitude=round(item.latitude, PUBLIC_COORDINATE_PRECISION),
                longitude=round(item.longitude, PUBLIC_COORDINATE_PRECISION),
                affected_count=item.complaint.affected_count,
                created_at=item.complaint.created_at,
            )
            for item in items
        ],
        limit=limit,
        offset=offset,
    )
