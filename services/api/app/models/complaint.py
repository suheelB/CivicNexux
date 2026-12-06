"""Complaints: the central record of the platform."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.db.types import enum_column
from app.models.enums import ComplaintCategory, ComplaintStatus, Severity


class Complaint(Base, TimestampMixin):
    """One citizen report, from submission to closure.

    Attributes:
        user_id: The citizen who filed it.
        location: ``geography(Point,4326)``; the geofence check runs against wards.
        category: Category assigned by the AI service.
        ai_score: Severity score 0-100 produced by the AI service.
        ai_severity: Severity bucket derived from ``ai_score``.
        ai_reason: One-line justification shown to citizens and officers.
        severity: Effective severity used by dispatch and SLA. Equals
            ``ai_severity`` until an officer overrides it; every override is also
            written to ``severity_overrides``.
        status: Current lifecycle state; each change is appended to ``events``.
        ward_id: Ward that contains ``location``.
        department_id: Department responsible; ``None`` until dispatch routing.
        officer_id: Officer named by the routing rule, or ``None`` for the inbox.
        road_owner: Who maintains the road (``corporation``, ``pwd``, ...). One of
            the routing dimensions; ``None`` until somebody records it.
        sla_due_at: Resolution deadline derived from ``sla_rules``.
        sla_warned_at: When the 75% warning was sent, so it is sent only once.
        escalated_at: When the breach escalation was sent, so it is sent only once.
        after_photo_url: Object key of the "after" photo. Required to resolve.
        duplicate_of: The original complaint this one duplicates.
        photo_urls: Object-storage keys, newest last.
        photo_meta: Per-photo metadata (key, dimensions, GPS read from EXIF). The
            stored image keeps no EXIF at all; GPS survives only here.
        client_id: Idempotency key the app generates once per complaint.
        text_note: Optional free text from the citizen, untranslated.
        voice_note_url: Object key of the optional voice note.
        accuracy_m: Location accuracy the device reported, in metres.
        affected_count: 1 for a new problem; on the original it grows by one for
            every duplicate merged into it.
        ai_analysis: The full AI verdict as returned by ``services/ai`` - model
            version, confidence, reason codes, measured cues and the context
            features used - kept verbatim so an officer override can be exported
            for retraining. ``ai_score``/``ai_severity``/``ai_reason`` stay as the
            queryable summary of it.
    """

    __tablename__ = "complaints"
    __table_args__ = (
        CheckConstraint("ai_score IS NULL OR (ai_score BETWEEN 0 AND 100)", name="ai_score_range"),
        CheckConstraint("duplicate_of IS NULL OR duplicate_of <> id", name="duplicate_of_not_self"),
        CheckConstraint("jsonb_typeof(photo_urls) = 'array'", name="photo_urls_is_array"),
        CheckConstraint("jsonb_typeof(photo_meta) = 'array'", name="photo_meta_is_array"),
        CheckConstraint("affected_count >= 1", name="affected_count_positive"),
        CheckConstraint("accuracy_m IS NULL OR accuracy_m >= 0", name="accuracy_non_negative"),
        CheckConstraint("jsonb_typeof(ai_analysis) = 'object'", name="ai_analysis_is_object"),
        # Idempotency: one complaint per (citizen, client-generated id). NULLs are
        # distinct in PostgreSQL, so complaints without a client_id are unaffected.
        UniqueConstraint("user_id", "client_id", name="uq_complaints_user_id_client_id"),
        # GiST for the geofence lookup, btree for the dashboard's filters.
        Index("ix_complaints_location", "location", postgresql_using="gist"),
        Index("ix_complaints_status", "status"),
        Index("ix_complaints_ward_id", "ward_id"),
        Index("ix_complaints_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    location: Mapped[Any] = mapped_column(
        Geography(geometry_type="POINT", srid=4326, spatial_index=False), nullable=False
    )
    category: Mapped[ComplaintCategory] = mapped_column(
        enum_column(ComplaintCategory, "complaint_category"), nullable=False
    )
    ai_score: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    ai_severity: Mapped[Severity | None] = mapped_column(
        enum_column(Severity, "severity"), nullable=True
    )
    ai_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    severity: Mapped[Severity | None] = mapped_column(
        enum_column(Severity, "complaint_severity"), nullable=True
    )
    status: Mapped[ComplaintStatus] = mapped_column(
        enum_column(ComplaintStatus, "complaint_status"),
        nullable=False,
        server_default=ComplaintStatus.SUBMITTED.value,
    )
    ward_id: Mapped[int | None] = mapped_column(
        ForeignKey("wards.id", ondelete="RESTRICT"), nullable=True
    )
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), nullable=True
    )
    officer_id: Mapped[int | None] = mapped_column(
        ForeignKey("officers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    road_owner: Mapped[str | None] = mapped_column(String(40), nullable=True)
    sla_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sla_warned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    escalated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    after_photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    duplicate_of: Mapped[int | None] = mapped_column(
        ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True, index=True
    )
    photo_urls: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    photo_meta: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    client_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    text_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    voice_note_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    accuracy_m: Mapped[float | None] = mapped_column(Double, nullable=True)
    affected_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    ai_analysis: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )

    def __repr__(self) -> str:
        """Return a debugging representation; coordinates are not included."""
        return f"Complaint(id={self.id!r}, status={self.status!r})"
