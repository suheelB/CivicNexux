"""Complaint submission: idempotency, owner text, media metadata and duplicates.

Adds the six columns the intake endpoint needs and nothing else. The duplicate
radius and window are application settings, not schema: tuning them must not need
a migration.

Revision ID: 0005_complaint_submission
Revises: 0004_auth_schema
Create Date: 2026-12-05
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_complaint_submission"
down_revision: str | None = "0004_auth_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the intake columns, their checks and the idempotency constraint."""
    op.add_column(
        "complaints",
        sa.Column(
            "photo_meta",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.add_column("complaints", sa.Column("client_id", sa.String(length=64), nullable=True))
    op.add_column("complaints", sa.Column("text_note", sa.Text(), nullable=True))
    op.add_column("complaints", sa.Column("voice_note_url", sa.Text(), nullable=True))
    op.add_column("complaints", sa.Column("accuracy_m", sa.Double(), nullable=True))
    op.add_column(
        "complaints",
        sa.Column("affected_count", sa.Integer(), nullable=False, server_default=sa.text("1")),
    )

    # Bare suffixes: the metadata naming convention turns them into ck_complaints_*.
    op.create_check_constraint(
        "photo_meta_is_array", "complaints", "jsonb_typeof(photo_meta) = 'array'"
    )
    op.create_check_constraint("affected_count_positive", "complaints", "affected_count >= 1")
    op.create_check_constraint(
        "accuracy_non_negative", "complaints", "accuracy_m IS NULL OR accuracy_m >= 0"
    )
    op.create_unique_constraint(
        "uq_complaints_user_id_client_id", "complaints", ["user_id", "client_id"]
    )


def downgrade() -> None:
    """Remove the intake columns and constraints."""
    op.drop_constraint("uq_complaints_user_id_client_id", "complaints", type_="unique")
    # Bare suffixes again: the naming convention re-prefixes whatever is passed.
    op.drop_constraint("photo_meta_is_array", "complaints", type_="check")
    op.drop_constraint("affected_count_positive", "complaints", type_="check")
    op.drop_constraint("accuracy_non_negative", "complaints", type_="check")
    op.drop_column("complaints", "affected_count")
    op.drop_column("complaints", "accuracy_m")
    op.drop_column("complaints", "voice_note_url")
    op.drop_column("complaints", "text_note")
    op.drop_column("complaints", "client_id")
    op.drop_column("complaints", "photo_meta")
