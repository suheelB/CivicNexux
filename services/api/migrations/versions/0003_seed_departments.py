"""Seed the three Davanagere City Corporation departments.

Data (not schema) migration, so every environment - local, CI, production - gets
the same departments from `alembic upgrade head` with no manual step. Ward rows
are separate: they come from the GeoJSON loader because the real boundary file
is not in the repository yet.

Contact addresses below are placeholders on the reserved `.example` domain; real
addresses and WhatsApp numbers come from the Corporation. Replace them with a
data migration when they are supplied.

Revision ID: 0003_seed_departments
Revises: 0002_core_schema
Create Date: 2026-12-04
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import insert as pg_insert

revision: str = "0003_seed_departments"
down_revision: str | None = "0002_core_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEPARTMENTS: list[dict[str, object]] = [
    {
        "code": "roads",
        "name_en": "Roads and Engineering",
        "name_kn": "ರಸ್ತೆ ಮತ್ತು ಎಂಜಿನಿಯರಿಂಗ್ ಇಲಾಖೆ",
        "categories": ["pothole", "road_damage"],
        "contact_email": "roads@davanagerecity.example",
        "contact_whatsapp": None,
    },
    {
        "code": "health_sanitation",
        "name_en": "Health and Sanitation",
        "name_kn": "ಆರೋಗ್ಯ ಮತ್ತು ಸ್ವಚ್ಛತೆ ಇಲಾಖೆ",
        "categories": ["garbage"],
        "contact_email": "health@davanagerecity.example",
        "contact_whatsapp": None,
    },
    {
        "code": "drainage",
        "name_en": "Drainage and Underground Drainage (UGD)",
        "name_kn": "ಒಳಚರಂಡಿ ಮತ್ತು ಭೂಗತ ಒಳಚರಂಡಿ (ಯುಜಿಡಿ) ಇಲಾಖೆ",
        "categories": ["drainage", "water_logging"],
        "contact_email": "drainage@davanagerecity.example",
        "contact_whatsapp": None,
    },
]

# TODO(kn-review): have the Kannada department names checked by the Corporation
# before they appear in an official complaint.


def upgrade() -> None:
    """Insert the departments, leaving existing rows untouched."""
    departments = sa.table(
        "departments",
        sa.column("code", sa.String),
        sa.column("name_en", sa.Text),
        sa.column("name_kn", sa.Text),
        sa.column("categories", sa.ARRAY(sa.String)),
        sa.column("contact_email", sa.Text),
        sa.column("contact_whatsapp", sa.String),
    )
    op.execute(
        pg_insert(departments).values(DEPARTMENTS).on_conflict_do_nothing(index_elements=["code"])
    )


def downgrade() -> None:
    """Remove exactly the three seeded departments."""
    codes = [str(department["code"]) for department in DEPARTMENTS]
    op.execute(
        sa.text("DELETE FROM departments WHERE code = ANY(:codes)").bindparams(
            sa.bindparam("codes", value=codes, type_=sa.ARRAY(sa.String))
        )
    )
