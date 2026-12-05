"""Department officers, the people who act on complaints in the dashboard."""

from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Officer(Base, TimestampMixin):
    """A staff member of one department, optionally tied to an account.

    Attributes:
        user_id: The account used to sign in, when the officer has one.
        department_id: Department the officer works for.
        ward_id: Ward the officer covers, or ``None`` for a department-wide role.
        full_name: Person's name; names are not translated.
        active: Retire an officer without deleting their audit trail.
    """

    __tablename__ = "officers"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, unique=True
    )
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    ward_id: Mapped[int | None] = mapped_column(
        ForeignKey("wards.id", ondelete="SET NULL"), nullable=True, index=True
    )
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str | None] = mapped_column(Text, nullable=True)
    whatsapp: Mapped[str | None] = mapped_column(String(16), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")

    def __repr__(self) -> str:
        """Return a debugging representation."""
        return f"Officer(id={self.id!r}, department_id={self.department_id!r})"
