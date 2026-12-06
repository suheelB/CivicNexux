"""SLA rules and officer severity overrides."""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    SmallInteger,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.db.types import enum_column
from app.models.enums import ComplaintCategory, Severity


class SlaRule(Base, TimestampMixin):
    """Hours allowed to resolve a complaint, per category and severity.

    The row with the most specific match wins at dispatch time; the API looks up
    ``(category, severity)`` and falls back to the category alone or to a
    severity-only default rule.

    Attributes:
        category: Category the rule applies to, or ``None`` for any category.
        severity: Severity the rule applies to, or ``None`` for any severity.
        hours: Resolution deadline in hours.
        active: Switch a rule off without deleting its history.
    """

    __tablename__ = "sla_rules"
    __table_args__ = (
        CheckConstraint("hours BETWEEN 1 AND 8760", name="hours_range"),
        # NULLs compare equal, so a second catch-all rule for one severity is
        # refused instead of silently losing to whichever row has the lower id.
        UniqueConstraint(
            "category",
            "severity",
            name="uq_sla_rules_category_severity",
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[ComplaintCategory | None] = mapped_column(
        enum_column(ComplaintCategory, "sla_rule_category"), nullable=True
    )
    severity: Mapped[Severity | None] = mapped_column(
        enum_column(Severity, "sla_rule_severity"), nullable=True
    )
    hours: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")

    def __repr__(self) -> str:
        """Return a debugging representation."""
        return (
            f"SlaRule(category={self.category!r}, severity={self.severity!r}, hours={self.hours!r})"
        )


class SeverityOverride(Base):
    """An officer's correction of the AI severity, kept for retraining.

    Every override is stored even when the officer later changes their mind, so
    the AI team can learn from the disagreement rather than only the final value.

    Attributes:
        complaint_id: Complaint whose severity was changed.
        officer_id: Who changed it.
        from_severity: Severity before the change.
        to_severity: Severity after the change.
        reason: Officer's justification, required.
        ai_score_snapshot: The AI score at override time, for retraining.
    """

    __tablename__ = "severity_overrides"

    id: Mapped[int] = mapped_column(primary_key=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    officer_id: Mapped[int] = mapped_column(
        ForeignKey("officers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    from_severity: Mapped[Severity] = mapped_column(
        enum_column(Severity, "override_from_severity"), nullable=False
    )
    to_severity: Mapped[Severity] = mapped_column(
        enum_column(Severity, "override_to_severity"), nullable=False
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    ai_score_snapshot: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)

    def __repr__(self) -> str:
        """Return a debugging representation."""
        return (
            f"SeverityOverride(complaint_id={self.complaint_id!r}, "
            f"{self.from_severity!r}->{self.to_severity!r})"
        )
