"""Departments that receive complaints, with their contact channels."""

from __future__ import annotations

from sqlalchemy import CheckConstraint, String, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Department(Base, TimestampMixin):
    """A corporation department and the complaint categories it owns.

    Attributes:
        code: Stable slug (``roads``, ``health_sanitation``, ``drainage``).
        categories: Category values this department is responsible for.
        contact_email: Where formal complaints are emailed.
        contact_whatsapp: WhatsApp number in E.164, or ``None`` when unknown.
    """

    __tablename__ = "departments"
    __table_args__ = (
        CheckConstraint("length(btrim(name_en)) > 0", name="name_en_not_blank"),
        CheckConstraint("length(btrim(name_kn)) > 0", name="name_kn_not_blank"),
        CheckConstraint(
            "contact_email ~* '^[^@[:space:]]+@[^@[:space:]]+\\.[^@[:space:]]+$'",
            name="contact_email_format",
        ),
        CheckConstraint(
            "contact_whatsapp IS NULL OR contact_whatsapp ~ '^\\+[1-9][0-9]{7,14}$'",
            name="contact_whatsapp_e164",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    name_en: Mapped[str] = mapped_column(Text, nullable=False)
    name_kn: Mapped[str] = mapped_column(Text, nullable=False)
    categories: Mapped[list[str]] = mapped_column(
        ARRAY(String(32)), nullable=False, server_default="{}"
    )
    contact_email: Mapped[str] = mapped_column(Text, nullable=False)
    contact_whatsapp: Mapped[str | None] = mapped_column(String(16), nullable=True)

    def __repr__(self) -> str:
        """Return a debugging representation."""
        return f"Department(code={self.code!r})"
