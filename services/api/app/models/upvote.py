"""One citizen's "I have this problem too" on somebody else's complaint.

The table exists so a support click is counted once per person and can be rate
limited: ``affected_count`` alone would grow on every retry. There is no update
path - an upvote is added or it is not - and the row keeps no free text.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Upvote(Base):
    """One citizen saying a complaint affects them too.

    Attributes:
        complaint_id: Complaint being supported. Upvoting the original is what
            raises ``complaints.affected_count``; a duplicate is never upvoted.
        user_id: Citizen who tapped. Never the complaint's own reporter.
        created_at: When it happened; the rate limit counts rows in the last hour.
    """

    __tablename__ = "upvotes"
    __table_args__ = (
        UniqueConstraint("complaint_id", "user_id", name="uq_upvotes_complaint_id_user_id"),
        Index("ix_upvotes_user_id_created_at", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    def __repr__(self) -> str:
        """Return a debugging representation."""
        return f"Upvote(complaint_id={self.complaint_id!r})"
