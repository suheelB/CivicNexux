"""Routing rules, dispatch retries and SLA escalation (chunk 6).

Adds:

* ``routing_rules`` - the configurable category + ward + road-owner table;
* ``complaints.officer_id`` / ``road_owner`` / ``sla_warned_at`` / ``escalated_at``
  / ``after_photo_url``;
* ``dispatch_log.purpose`` / ``next_attempt_at``;
* the ``forwarded`` and ``reopened`` statuses and the chunk-6 event types in the
  existing CHECK constraints;
* the four default SLA rows (Critical 24 h, High 72 h, Medium 7 d, Low 14 d);
* one catch-all routing rule per seeded department category.

Statuses and event types are ``VARCHAR`` + ``CHECK`` columns (see
``app.db.types.enum_column``), so widening them is an ordinary constraint swap.

Revision ID: 0007_routing_dispatch_sla
Revises: 0006_ai_analysis
Create Date: 2026-12-06
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0007_routing_dispatch_sla"
down_revision: str | None = "0006_ai_analysis"
branch_labels = None
depends_on = None

#: Statuses after chunk 6, in lifecycle order. ``dispatched``/``acknowledged`` stay
#: for rows written by earlier chunks.
STATUSES = (
    "submitted",
    "ai_verified",
    "forwarded",
    "dispatched",
    "acknowledged",
    "in_progress",
    "resolved",
    "reopened",
    "closed",
    "duplicate",
    "rejected",
)
STATUSES_BEFORE = tuple(value for value in STATUSES if value not in {"forwarded", "reopened"})

EVENT_TYPES = (
    "created",
    "status_changed",
    "severity_overridden",
    "dispatched",
    "duplicate_linked",
    "photo_added",
    "data_deletion_requested",
    "ai_analyzed",
    "ai_fallback",
    "routed",
    "dispatch_failed",
    "sla_warning",
    "sla_breached",
)
EVENT_TYPES_BEFORE = EVENT_TYPES[:9]

PURPOSES = ("dispatch", "sla_warning", "sla_escalation")

#: Default SLA windows, mirrored by ``Settings.sla_hours_*``.
SLA_DEFAULTS = (("critical", 24), ("high", 72), ("medium", 168), ("low", 336))


def _in_list(values: tuple[str, ...]) -> str:
    """Render a SQL ``IN`` list of quoted literals.

    Args:
        values: Literals to quote.

    Returns:
        str: ``'a', 'b', 'c'``.
    """
    return ", ".join(f"'{value}'" for value in values)


def upgrade() -> None:
    """Widen the vocabularies, add the new columns and seed the defaults."""
    # --- statuses and event types -----------------------------------------
    # Alembic applies the metadata naming convention to these names, so the short
    # form is what a full ``ck_complaints_...`` would otherwise be prefixed onto.
    op.drop_constraint("complaint_status", "complaints", type_="check")
    op.create_check_constraint(
        "complaint_status", "complaints", f"status IN ({_in_list(STATUSES)})"
    )

    for column, short_name in (
        ("from_status", "event_from_status"),
        ("to_status", "event_to_status"),
    ):
        op.drop_constraint(short_name, "events", type_="check")
        op.create_check_constraint(
            short_name, "events", f"{column} IS NULL OR {column} IN ({_in_list(STATUSES)})"
        )

    op.drop_constraint("event_type", "events", type_="check")
    op.create_check_constraint("event_type", "events", f"event_type IN ({_in_list(EVENT_TYPES)})")

    # --- complaints -------------------------------------------------------
    op.add_column("complaints", sa.Column("officer_id", sa.Integer(), nullable=True))
    op.add_column("complaints", sa.Column("road_owner", sa.String(40), nullable=True))
    op.add_column(
        "complaints", sa.Column("sla_warned_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "complaints", sa.Column("escalated_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("complaints", sa.Column("after_photo_url", sa.Text(), nullable=True))
    op.create_foreign_key(
        None, "complaints", "officers", ["officer_id"], ["id"], ondelete="SET NULL"
    )
    op.create_index("ix_complaints_officer_id", "complaints", ["officer_id"])

    # --- dispatch_log -----------------------------------------------------
    op.add_column(
        "dispatch_log",
        sa.Column("purpose", sa.String(32), nullable=False, server_default="dispatch"),
    )
    op.create_check_constraint(
        "dispatch_purpose", "dispatch_log", f"purpose IN ({_in_list(PURPOSES)})"
    )
    op.add_column(
        "dispatch_log",
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_dispatch_log_next_attempt_at", "dispatch_log", ["next_attempt_at"])

    # --- routing_rules ----------------------------------------------------
    op.create_table(
        "routing_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "category",
            sa.Enum(
                "pothole",
                "road_damage",
                "garbage",
                "drainage",
                "water_logging",
                "other",
                name="routing_rule_category",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=True,
        ),
        sa.Column(
            "ward_id",
            sa.Integer(),
            sa.ForeignKey("wards.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("road_owner", sa.String(40), nullable=True),
        sa.Column(
            "department_id",
            sa.Integer(),
            sa.ForeignKey("departments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "officer_id",
            sa.Integer(),
            sa.ForeignKey("officers.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="0"),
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
        sa.UniqueConstraint(
            "category",
            "ward_id",
            "road_owner",
            name="uq_routing_rules_selector",
            postgresql_nulls_not_distinct=True,
        ),
        sa.CheckConstraint(
            "road_owner IS NULL OR length(btrim(road_owner)) > 0",
            name="road_owner_not_blank",
        ),
        sa.CheckConstraint("priority >= 0", name="priority_non_negative"),
    )
    op.create_index("ix_routing_rules_ward_id", "routing_rules", ["ward_id"])
    op.create_index("ix_routing_rules_department_id", "routing_rules", ["department_id"])
    op.create_index("ix_routing_rules_officer_id", "routing_rules", ["officer_id"])

    # --- make the SLA selector unique with NULLs equal --------------------
    # Raw SQL: the constraint predates the naming convention, and Alembic would
    # re-prefix an explicit name. PostgreSQL 15+ spells the NULL rule inline.
    op.execute("ALTER TABLE sla_rules DROP CONSTRAINT uq_sla_rules_category_severity")
    op.execute(
        "ALTER TABLE sla_rules ADD CONSTRAINT uq_sla_rules_category_severity "
        "UNIQUE NULLS NOT DISTINCT (category, severity)"
    )

    # --- seed the SLA defaults and one rule per department category -------
    for severity, hours in SLA_DEFAULTS:
        op.execute(
            sa.text(
                "INSERT INTO sla_rules (category, severity, hours) "
                "SELECT NULL, :severity, :hours "
                "WHERE NOT EXISTS ("
                "  SELECT 1 FROM sla_rules WHERE category IS NULL AND severity = :severity"
                ")"
            ).bindparams(severity=severity, hours=hours)
        )

    op.execute(
        sa.text(
            "INSERT INTO routing_rules (category, department_id) "
            "SELECT owned.category, department.id "
            "FROM departments AS department "
            "CROSS JOIN LATERAL unnest(department.categories) AS owned(category) "
            "WHERE NOT EXISTS ("
            "  SELECT 1 FROM routing_rules AS existing "
            "  WHERE existing.category = owned.category "
            "    AND existing.ward_id IS NULL AND existing.road_owner IS NULL"
            ")"
        )
    )


def downgrade() -> None:
    """Remove chunk 6 and restore the chunk-5 vocabularies.

    Raises:
        RuntimeError: A complaint or event already carries ``forwarded`` or
            ``reopened``. Rewriting those rows would falsify the audit trail, so the
            downgrade stops and asks for a manual decision instead.
    """
    connection = op.get_bind()
    in_use = connection.execute(
        sa.text("SELECT count(*) FROM complaints WHERE status IN ('forwarded', 'reopened')")
    ).scalar_one()
    if int(in_use):
        raise RuntimeError(
            "cannot downgrade 0007: complaints hold forwarded/reopened rows; "
            "decide their new status before removing the chunk-6 vocabulary"
        )

    op.execute(
        sa.text(
            "DELETE FROM routing_rules "
            "WHERE ward_id IS NULL AND road_owner IS NULL AND officer_id IS NULL"
        )
    )
    op.execute(
        sa.text(
            "DELETE FROM sla_rules WHERE category IS NULL "
            "AND severity IN ('critical', 'high', 'medium', 'low')"
        )
    )
    op.execute("ALTER TABLE sla_rules DROP CONSTRAINT uq_sla_rules_category_severity")
    op.execute(
        "ALTER TABLE sla_rules ADD CONSTRAINT uq_sla_rules_category_severity "
        "UNIQUE (category, severity)"
    )

    op.drop_index("ix_routing_rules_officer_id", table_name="routing_rules")
    op.drop_index("ix_routing_rules_department_id", table_name="routing_rules")
    op.drop_index("ix_routing_rules_ward_id", table_name="routing_rules")
    op.drop_table("routing_rules")

    op.drop_index("ix_dispatch_log_next_attempt_at", table_name="dispatch_log")
    op.drop_column("dispatch_log", "next_attempt_at")
    op.drop_constraint("dispatch_purpose", "dispatch_log", type_="check")
    op.drop_column("dispatch_log", "purpose")

    op.drop_index("ix_complaints_officer_id", table_name="complaints")
    # Raw SQL: the naming convention cannot derive this name from a bare
    # ``drop_constraint(None, ...)``.
    op.execute("ALTER TABLE complaints DROP CONSTRAINT fk_complaints_officer_id_officers")
    op.drop_column("complaints", "after_photo_url")
    op.drop_column("complaints", "escalated_at")
    op.drop_column("complaints", "sla_warned_at")
    op.drop_column("complaints", "road_owner")
    op.drop_column("complaints", "officer_id")

    op.drop_constraint("event_type", "events", type_="check")
    op.create_check_constraint(
        "event_type", "events", f"event_type IN ({_in_list(EVENT_TYPES_BEFORE)})"
    )
    for column, short_name in (
        ("to_status", "event_to_status"),
        ("from_status", "event_from_status"),
    ):
        op.drop_constraint(short_name, "events", type_="check")
        op.create_check_constraint(
            short_name,
            "events",
            f"{column} IS NULL OR {column} IN ({_in_list(STATUSES_BEFORE)})",
        )

    op.drop_constraint("complaint_status", "complaints", type_="check")
    op.create_check_constraint(
        "complaint_status", "complaints", f"status IN ({_in_list(STATUSES_BEFORE)})"
    )
