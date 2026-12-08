"""Request and response models for tracking and community features (chunk 10)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import (
    ComplaintCategory,
    ComplaintStatus,
    EventType,
    UserRole,
)


class TimelineEventOut(BaseModel):
    """One audit row, as the citizen sees it on the timeline.

    ``note`` is the reason an officer (or the citizen) recorded for a status
    change; it is the only free text in the event payload that is ever exposed.
    """

    id: int
    event_type: EventType
    from_status: ComplaintStatus | None = None
    to_status: ComplaintStatus | None = None
    actor_role: UserRole | None = None
    note: str | None = None
    created_at: datetime


class ComplaintTimelineOut(BaseModel):
    """A complaint plus its story, oldest event first."""

    complaint_id: int
    category: ComplaintCategory
    status: ComplaintStatus
    affected_count: int
    before_photo_urls: list[str] = Field(default_factory=list)
    after_photo_url: str | None = None
    created_at: datetime
    items: list[TimelineEventOut] = Field(default_factory=list)


class UpvoteOut(BaseModel):
    """The result of "I have this problem too"."""

    complaint_id: int
    affected_count: int
    counted: bool = Field(description="False when this citizen had already supported it.")


class ReopenIn(BaseModel):
    """The citizen's reason for reopening a resolved complaint."""

    reason: str = Field(
        min_length=3,
        max_length=500,
        description="Why the problem is still there, in the citizen's language.",
    )


class WardStatsOut(BaseModel):
    """One ward's open/resolved counts and average resolution time."""

    code: str
    ward_number: int
    name_en: str
    name_kn: str
    open_count: int
    resolved_count: int
    avg_resolution_hours: float | None = None


class WardStatsListOut(BaseModel):
    """Every ward, ordered by ward number."""

    items: list[WardStatsOut] = Field(default_factory=list)
