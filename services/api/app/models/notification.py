"""Citizen notifications and the log of every delivery attempt.

Two tables, for the same reason ``dispatch_log`` exists next to ``complaints``:

* ``notifications`` is the thing the citizen sees in ``GET /notifications`` - one
  row per milestone, already written in their language;
* ``notification_deliveries`` is the audit - one row per channel call, so "push
  failed and the SMS fallback worked" is visible instead of inferred.

The body is stored as text rather than re-rendered on read: the message the citizen
received must not change when a template is edited later. No phone number, token or
name is stored in either table; the delivery ``recipient`` column is masked.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.db.types import enum_column
from app.models.enums import (
    NotificationChannel,
    NotificationKind,
    NotificationStatus,
)


class Notification(Base, TimestampMixin):
    """One localized message about one complaint.

    Attributes:
        user_id: Citizen addressed. Their account locale decided the language.
        complaint_id: Complaint the message is about.
        kind: Which milestone triggered it.
        locale: ``en`` or ``kn`` - the language this row was written in.
        title: Message title, already localized.
        body: Message body, already localized. Includes the after-photo link for a
            resolution when one was available at send time.
        status: Pending, sent, failed or skipped.
        channel: Channel that delivered it, or ``None`` when nothing was delivered.
        provider_message_id: Identifier returned by FCM or the SMS provider.
        error: Why it was skipped or failed. Never contains PII or a token.
        sent_at: When a provider accepted the message.
    """

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("locale IN ('en', 'kn')", name="locale_supported"),
        CheckConstraint("(status <> 'sent') OR sent_at IS NOT NULL", name="sent_has_timestamp"),
        CheckConstraint("(status <> 'sent') OR channel IS NOT NULL", name="sent_has_channel"),
        Index("ix_notifications_user_id_created_at", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[NotificationKind] = mapped_column(
        enum_column(NotificationKind, "notification_kind"), nullable=False
    )
    locale: Mapped[str] = mapped_column(String(5), nullable=False, server_default="en")
    title: Mapped[str] = mapped_column(Text, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[NotificationStatus] = mapped_column(
        enum_column(NotificationStatus, "notification_status"),
        nullable=False,
        server_default=NotificationStatus.PENDING.value,
    )
    channel: Mapped[NotificationChannel | None] = mapped_column(
        enum_column(NotificationChannel, "notification_channel", length=16), nullable=True
    )
    provider_message_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        """Return a debugging representation; the body is not included."""
        return f"Notification(id={self.id!r}, kind={self.kind!r}, status={self.status!r})"


class NotificationDelivery(Base, TimestampMixin):
    """One attempt to deliver a notification over one channel.

    Attributes:
        notification_id: Notification being delivered.
        channel: Push or SMS.
        attempt: 1-based attempt number for this notification and channel.
        status: Pending, sent, failed or skipped.
        recipient: Masked address (``***radio`` style), enough to tell two attempts
            apart without storing a token or a phone number.
        provider_message_id: Identifier returned by the provider.
        error: Failure description, when ``status`` is ``failed``.
        sent_at: When the provider accepted the message.
    """

    __tablename__ = "notification_deliveries"
    __table_args__ = (
        CheckConstraint("attempt >= 1", name="attempt_positive"),
        CheckConstraint("(status <> 'sent') OR sent_at IS NOT NULL", name="sent_has_timestamp"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    notification_id: Mapped[int] = mapped_column(
        ForeignKey("notifications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    channel: Mapped[NotificationChannel] = mapped_column(
        enum_column(NotificationChannel, "notification_delivery_channel", length=16),
        nullable=False,
    )
    attempt: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="1")
    status: Mapped[NotificationStatus] = mapped_column(
        enum_column(NotificationStatus, "notification_delivery_status"),
        nullable=False,
        server_default=NotificationStatus.PENDING.value,
    )
    recipient: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider_message_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        """Return a debugging representation; the recipient stays masked."""
        return (
            f"NotificationDelivery(id={self.id!r}, channel={self.channel!r}, "
            f"status={self.status!r})"
        )
