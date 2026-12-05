"""Request and response models for complaints.

Response bodies carry no phone number, no phone hash and no citizen name: the only
identity in a complaint response is the complaint id.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ComplaintCategory, ComplaintStatus, Severity


class WardBrief(BaseModel):
    """Just enough of a ward for a complaint card."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    ward_number: int
    code: str
    name_en: str
    name_kn: str


class ComplaintOut(BaseModel):
    """One complaint as its owner or a staff member sees it."""

    id: int
    client_id: str | None = None
    category: ComplaintCategory
    status: ComplaintStatus
    severity: Severity | None = None
    ai_score: int | None = None
    ai_severity: Severity | None = None
    ai_reason: str | None = None
    latitude: float
    longitude: float
    accuracy_m: float | None = None
    ward: WardBrief | None = None
    duplicate_of: int | None = None
    affected_count: int
    text_note: str | None = None
    voice_note_url: str | None = None
    photo_urls: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class PublicComplaintOut(BaseModel):
    """A complaint as the anonymous public map sees it.

    No photos, no notes, no owner, and the coordinate is rounded to three decimals
    (about 110 m) so the map shows the neighbourhood without pointing at a house.
    """

    id: int
    category: ComplaintCategory
    status: ComplaintStatus
    severity: Severity | None = None
    ward: WardBrief | None = None
    latitude: float
    longitude: float
    affected_count: int
    created_at: datetime


class PublicComplaintListOut(BaseModel):
    """A page of public complaints."""

    items: list[PublicComplaintOut]
    limit: int
    offset: int
