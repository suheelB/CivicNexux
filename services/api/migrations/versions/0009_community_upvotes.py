"""Community upvotes: one row per citizen per complaint (chunk 10).

Revision ID: 0009_community_upvotes
Revises: 0008_citizen_notifications
Create Date: 2026-12-08
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0009_community_upvotes"
down_revision: str | None = "0008_citizen_notifications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the ``upvotes`` table and the indexes the timeline and limiter need."""
    op.create_table(
        "upvotes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "complaint_id",
            sa.Integer(),
            sa.ForeignKey("complaints.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("complaint_id", "user_id", name="uq_upvotes_complaint_id_user_id"),
    )
    op.create_index("ix_upvotes_complaint_id", "upvotes", ["complaint_id"])
    op.create_index("ix_upvotes_user_id_created_at", "upvotes", ["user_id", "created_at"])


def downgrade() -> None:
    """Drop the upvote table."""
    op.drop_index("ix_upvotes_user_id_created_at", table_name="upvotes")
    op.drop_index("ix_upvotes_complaint_id", table_name="upvotes")
    op.drop_table("upvotes")
