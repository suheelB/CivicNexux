"""Append-only audit trail for complaint state changes.

Rows are written by the API whenever a complaint changes. PostgreSQL triggers
(created by migration ``0002_core_schema``) reject ``UPDATE``, ``DELETE`` and
``TRUNCATE`` on this table, so the audit cannot be rewritten by the application
or by hand.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import enum_column
from app.models.enums import ComplaintStatus, EventType, UserRole


class Event(Base):
    """One immutable record of something that happened to a complaint.

    Attributes:
        complaint_id: The complaint the event belongs to.
        event_type: Kind of change.
        actor_id: ``users.id`` of whoever acted, or ``None`` for system events.
        actor_role: Role the actor held at the time.
        from_status: Previous status, for status changes.
        to_status: New status, for status changes.
        payload: Extra context (overrides, dispatch ids, ...). Never PII.
        created_at: When it happened. There is deliberately no ``updated_at``.
    """

    __tablename__ = "events"
    __table_args__ = (Index("ix_events_complaint_id_created_at", "complaint_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="RESTRICT"), nullable=False
    )
    event_type: Mapped[EventType] = mapped_column(
        enum_column(EventType, "event_type"), nullable=False
    )
    actor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_role: Mapped[UserRole | None] = mapped_column(
        enum_column(UserRole, "event_actor_role"), nullable=True
    )
    from_status: Mapped[ComplaintStatus | None] = mapped_column(
        enum_column(ComplaintStatus, "event_from_status"), nullable=True
    )
    to_status: Mapped[ComplaintStatus | None] = mapped_column(
        enum_column(ComplaintStatus, "event_to_status"), nullable=True
    )
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    def __repr__(self) -> str:
        """Return a debugging representation."""
        return f"Event(id={self.id!r}, type={self.event_type!r})"
