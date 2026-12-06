"""Delivery of complaints to departments (email / WhatsApp)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.db.types import enum_column
from app.models.enums import DispatchChannel, DispatchPurpose, DispatchStatus


class DispatchLog(Base, TimestampMixin):
    """One attempt to send a complaint to a department.

    Attempts are appended, never overwritten: a failed send and its retry are two
    rows, which is what an audit needs.

    Attributes:
        complaint_id: Complaint that was sent.
        department_id: Recipient department.
        channel: Email or WhatsApp.
        purpose: Why the message went out: the complaint itself, an SLA warning or
            an SLA escalation. One table keeps every outbound message auditable.
        status: Pending, sent or failed.
        attempt: 1-based attempt number for this complaint, purpose and channel.
        next_attempt_at: When the beat should retry a failed attempt; ``NULL`` once
            it succeeded or when the attempts are spent.
        recipient: The address that was used. Department contact, not citizen PII.
        provider_message_id: Identifier returned by the sending provider.
        error: Failure description, when ``status`` is ``failed``.
        sent_at: When the provider accepted the message.
    """

    __tablename__ = "dispatch_log"
    __table_args__ = (
        CheckConstraint("attempt >= 1", name="attempt_positive"),
        CheckConstraint("(status <> 'sent') OR sent_at IS NOT NULL", name="sent_has_timestamp"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    channel: Mapped[DispatchChannel] = mapped_column(
        enum_column(DispatchChannel, "dispatch_channel"), nullable=False
    )
    purpose: Mapped[DispatchPurpose] = mapped_column(
        enum_column(DispatchPurpose, "dispatch_purpose"),
        nullable=False,
        server_default=DispatchPurpose.DISPATCH.value,
    )
    status: Mapped[DispatchStatus] = mapped_column(
        enum_column(DispatchStatus, "dispatch_status"),
        nullable=False,
        server_default=DispatchStatus.PENDING.value,
    )
    attempt: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="1")
    recipient: Mapped[str] = mapped_column(Text, nullable=False)
    provider_message_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    def __repr__(self) -> str:
        """Return a debugging representation."""
        return f"DispatchLog(id={self.id!r}, channel={self.channel!r}, status={self.status!r})"
