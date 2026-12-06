"""Citizen notifications, device tokens and their delivery log (chunk 7).

Creates:

* ``device_tokens`` - the FCM address of each app install;
* ``notifications`` - one localized message per milestone, kept as sent;
* ``notification_deliveries`` - one row per channel call, including the SMS
  fallback that rescued a failed push.

Revision ID: 0008_citizen_notifications
Revises: 0007_routing_dispatch_sla
Create Date: 2026-12-06
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0008_citizen_notifications"
down_revision: str | None = "0007_routing_dispatch_sla"
branch_labels = None
depends_on = None

#: Milestones that notify a citizen.
KINDS = ("received", "forwarded", "in_progress", "resolved", "reopened", "duplicate_merged")
CHANNELS = ("push", "sms")
STATUSES = ("pending", "sent", "failed", "skipped")


def _notifications_enum(name: str, values: tuple[str, ...], length: int = 32) -> sa.Enum:
    """Return a ``VARCHAR`` + ``CHECK`` enum type for one vocabulary.

    Args:
        name: Constraint name, for example ``notification_kind``.
        values: Stored literals.
        length: Maximum stored length.

    Returns:
        sa.Enum: A non-native enum column type.
    """
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=length)


def upgrade() -> None:
    """Create the three chunk-7 tables and their indexes."""
    op.create_table(
        "device_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token", sa.Text(), nullable=False),
        sa.Column("platform", sa.String(16), nullable=False, server_default="android"),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("token", name="uq_device_tokens_token"),
        sa.CheckConstraint("platform IN ('android', 'ios', 'web')", name="platform_supported"),
    )
    op.create_index("ix_device_tokens_user_id", "device_tokens", ["user_id"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "complaint_id",
            sa.Integer(),
            sa.ForeignKey("complaints.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", _notifications_enum("notification_kind", KINDS), nullable=False),
        sa.Column("locale", sa.String(5), nullable=False, server_default="en"),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "status",
            _notifications_enum("notification_status", STATUSES),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "channel",
            _notifications_enum("notification_channel", CHANNELS, length=16),
            nullable=True,
        ),
        sa.Column("provider_message_id", sa.String(120), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("locale IN ('en', 'kn')", name="locale_supported"),
        sa.CheckConstraint("(status <> 'sent') OR sent_at IS NOT NULL", name="sent_has_timestamp"),
        sa.CheckConstraint("(status <> 'sent') OR channel IS NOT NULL", name="sent_has_channel"),
    )
    op.create_index("ix_notifications_complaint_id", "notifications", ["complaint_id"])
    op.create_index(
        "ix_notifications_user_id_created_at", "notifications", ["user_id", "created_at"]
    )

    op.create_table(
        "notification_deliveries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "notification_id",
            sa.Integer(),
            sa.ForeignKey("notifications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "channel",
            _notifications_enum("notification_delivery_channel", CHANNELS, length=16),
            nullable=False,
        ),
        sa.Column("attempt", sa.SmallInteger(), nullable=False, server_default="1"),
        sa.Column(
            "status",
            _notifications_enum("notification_delivery_status", STATUSES),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("recipient", sa.Text(), nullable=True),
        sa.Column("provider_message_id", sa.String(120), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("attempt >= 1", name="attempt_positive"),
        sa.CheckConstraint("(status <> 'sent') OR sent_at IS NOT NULL", name="sent_has_timestamp"),
    )
    op.create_index(
        "ix_notification_deliveries_notification_id",
        "notification_deliveries",
        ["notification_id"],
    )


def downgrade() -> None:
    """Drop the notification tables; nothing else references them."""
    op.drop_index(
        "ix_notification_deliveries_notification_id", table_name="notification_deliveries"
    )
    op.drop_table("notification_deliveries")
    op.drop_index("ix_notifications_user_id_created_at", table_name="notifications")
    op.drop_index("ix_notifications_complaint_id", table_name="notifications")
    op.drop_table("notifications")
    op.drop_index("ix_device_tokens_user_id", table_name="device_tokens")
    op.drop_table("device_tokens")
