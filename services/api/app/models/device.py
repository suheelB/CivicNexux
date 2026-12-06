"""FCM device registrations.

A push message needs an address. FCM tokens belong to an app install, not to a
person: the same phone can be used by another account tomorrow, so the token row
follows whoever registered it last. Only the newest active token is used for a
notification, which keeps a stale install from receiving another citizen's update.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class DeviceToken(Base, TimestampMixin):
    """One app install that can receive push notifications.

    Attributes:
        user_id: Account that registered the token most recently.
        token: FCM registration token. Unique, so re-registering updates the owner
            instead of duplicating the address.
        platform: ``android``, ``ios`` or ``web``.
        last_seen_at: When the app last handed the token over; the newest row is the
            one notifications use.
        active: ``False`` after the app unregisters or FCM reports the token dead.
    """

    __tablename__ = "device_tokens"
    __table_args__ = (
        CheckConstraint("platform IN ('android', 'ios', 'web')", name="platform_supported"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    platform: Mapped[str] = mapped_column(String(16), nullable=False, server_default="android")
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")

    def __repr__(self) -> str:
        """Return a debugging representation; the token itself is never printed."""
        return f"DeviceToken(id={self.id!r}, platform={self.platform!r}, active={self.active!r})"
