"""AI analysis: the POI table, the stored verdict and two new audit events.

Three changes, all of them needed before the Celery task can store a verdict:

1. ``pois`` - schools, hospitals and markets, so severity can rise near them;
2. ``complaints.ai_analysis`` - the verdict as the AI service returned it, kept
   verbatim for retraining next to the summary columns that already exist;
3. the ``event_type`` check gains ``ai_analyzed`` and ``ai_fallback``.

Revision ID: 0006_ai_analysis
Revises: 0005_complaint_submission
Create Date: 2026-12-06
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geography
from sqlalchemy.dialects import postgresql

revision: str = "0006_ai_analysis"
down_revision: str | None = "0005_complaint_submission"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: The full vocabulary after this migration. The check is rewritten rather than
#: altered in place because ``event_type`` is VARCHAR + CHECK, not a PostgreSQL
#: enum - which is exactly why adding a value here is an ordinary migration.
_EVENT_TYPES = (
    "created",
    "status_changed",
    "severity_overridden",
    "dispatched",
    "duplicate_linked",
    "photo_added",
    "data_deletion_requested",
    "ai_analyzed",
    "ai_fallback",
)
_POI_KINDS = ("school", "hospital", "market")


def _in_list(column: str, values: Sequence[str]) -> str:
    """Return a SQL ``IN`` clause with quoted literals."""
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({quoted})"


def upgrade() -> None:
    """Create ``pois``, add ``complaints.ai_analysis`` and extend the event types."""
    op.create_table(
        "pois",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("name_en", sa.Text(), nullable=False),
        sa.Column("name_kn", sa.Text(), nullable=False),
        sa.Column("location", Geography(geometry_type="POINT", srid=4326), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        # Bare suffixes: the metadata naming convention turns these into
        # ck_pois_* / uq_pois_* (see db/base.py).
        sa.CheckConstraint(_in_list("kind", _POI_KINDS), name="poi_kind"),
        sa.CheckConstraint("length(btrim(name_en)) > 0", name="name_en_not_blank"),
        sa.CheckConstraint("length(btrim(name_kn)) > 0", name="name_kn_not_blank"),
        sa.UniqueConstraint("kind", "name_en", name="kind_name"),
    )
    op.create_index("ix_pois_location", "pois", ["location"], postgresql_using="gist")
    op.create_index("ix_pois_kind", "pois", ["kind"])

    op.add_column(
        "complaints",
        sa.Column(
            "ai_analysis",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.create_check_constraint(
        "ai_analysis_is_object", "complaints", "jsonb_typeof(ai_analysis) = 'object'"
    )

    # Bare suffixes here too: Alembic re-applies the naming convention to whatever
    # name it is given, including a fully prefixed one.
    op.drop_constraint("event_type", "events", type_="check")
    op.create_check_constraint("event_type", "events", _in_list("event_type", _EVENT_TYPES))


def downgrade() -> None:
    """Remove the AI columns, the POI table and the two new event types."""
    op.drop_constraint("event_type", "events", type_="check")
    op.create_check_constraint("event_type", "events", _in_list("event_type", _EVENT_TYPES[:-2]))

    op.drop_constraint("ai_analysis_is_object", "complaints", type_="check")
    op.drop_column("complaints", "ai_analysis")

    op.drop_index("ix_pois_kind", table_name="pois")
    op.drop_index("ix_pois_location", table_name="pois")
    op.drop_table("pois")
