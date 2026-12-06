"""Configurable routing rules: category + ward + road owner -> department/officer.

The table is deliberately small and data-driven: an officer of the Corporation can
add a row (no deploy) to say "potholes in ward 7 whose road belongs to the PWD go to
the Roads and Engineering duty engineer". :mod:`app.routing.engine` picks the most
specific matching row, so a general rule (category only) still covers everything the
specific rows do not.

Attributes:
    category: Category the rule matches, or ``None`` for any category.
    ward_id: Ward the rule matches, or ``None`` for any ward.
    road_owner: Road owner the rule matches (``corporation``, ``pwd``, ...), or
        ``None`` for any owner. Free text on purpose: road ownership is a
        Corporation taxonomy that changes without a code release.
    department_id: Department that receives the complaint.
    officer_id: Optional named officer; ``None`` means "the department's inbox".
    priority: Tie-break between equally specific rules; higher wins first.
    active: Switch a rule off without deleting the audit of past dispatches.
"""

from __future__ import annotations

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.db.types import enum_column
from app.models.enums import ComplaintCategory


class RoutingRule(Base, TimestampMixin):
    """One row of the routing table.

    ``(category, ward_id, road_owner)`` identifies a rule and must be unique with
    NULLs treated as equal values (``NULLS NOT DISTINCT``), otherwise two "any ward"
    rules for the same category could disagree and the winner would depend on row
    order rather than on configuration.
    """

    __tablename__ = "routing_rules"
    __table_args__ = (
        UniqueConstraint(
            "category",
            "ward_id",
            "road_owner",
            name="uq_routing_rules_selector",
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint(
            "road_owner IS NULL OR length(btrim(road_owner)) > 0",
            name="road_owner_not_blank",
        ),
        CheckConstraint("priority >= 0", name="priority_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[ComplaintCategory | None] = mapped_column(
        enum_column(ComplaintCategory, "routing_rule_category"), nullable=True
    )
    ward_id: Mapped[int | None] = mapped_column(
        ForeignKey("wards.id", ondelete="CASCADE"), nullable=True, index=True
    )
    road_owner: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # A rule without its department is meaningless, so removing a department
    # removes its routing rows. Complaints and dispatch rows stay RESTRICT-ed.
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    officer_id: Mapped[int | None] = mapped_column(
        ForeignKey("officers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    priority: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")

    def __repr__(self) -> str:
        """Return a debugging representation."""
        return (
            f"RoutingRule(id={self.id!r}, category={self.category!r}, "
            f"ward_id={self.ward_id!r}, road_owner={self.road_owner!r})"
        )
