"""Wards: the 45 Davanagere City Corporation areas, stored as polygons.

The polygon layer is the geofence. A complaint whose point is not covered by any
ward row is outside Davanagere and must be rejected.
"""

from __future__ import annotations

from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import CheckConstraint, Index, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Ward(Base, TimestampMixin):
    """One corporation ward with its boundary.

    The GiST index on ``geom`` is created by migration ``0002_core_schema``
    (``spatial_index=False`` here so the index name and DDL live in one
    reviewable place) as ``ix_wards_geom``.

    Attributes:
        ward_number: Official ward number, 1-45.
        code: Stable short code (``W01``) used by imports and URLs.
        name_en: Ward name in English.
        name_kn: Ward name in Kannada.
        geom: Boundary as a valid ``MultiPolygon`` in EPSG:4326.
    """

    __tablename__ = "wards"
    __table_args__ = (
        CheckConstraint("ward_number BETWEEN 1 AND 45", name="ward_number_range"),
        CheckConstraint("ST_IsValid(geom)", name="geom_valid"),
        CheckConstraint("GeometryType(geom) = 'MULTIPOLYGON'", name="geom_multipolygon"),
        CheckConstraint("length(btrim(name_en)) > 0", name="name_en_not_blank"),
        CheckConstraint("length(btrim(name_kn)) > 0", name="name_kn_not_blank"),
        Index("ix_wards_geom", "geom", postgresql_using="gist"),
        Index("ix_wards_ward_number", "ward_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ward_number: Mapped[int] = mapped_column(SmallInteger, nullable=False, unique=True)
    code: Mapped[str] = mapped_column(String(8), nullable=False, unique=True)
    name_en: Mapped[str] = mapped_column(Text, nullable=False)
    name_kn: Mapped[str] = mapped_column(Text, nullable=False)
    geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="MULTIPOLYGON", srid=4326, spatial_index=False),
        nullable=False,
    )

    def __repr__(self) -> str:
        """Return a debugging representation without the geometry payload."""
        return f"Ward(ward_number={self.ward_number!r}, code={self.code!r})"
