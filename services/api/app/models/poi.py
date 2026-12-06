"""Points of interest used to raise severity near sensitive places.

A pothole outside a school gate is a different problem from the same pothole in a
dead-end lane, but a photo cannot show that. The complaint's coordinates can: this
table holds the corporation's schools, hospitals and markets, and the analysis job
asks PostGIS for the distance to the nearest one of each kind.

The table is deliberately tiny - no boundaries, no catchment areas - because the
only question the severity model asks is "how far is the nearest one". A real
facility list arrives from the corporation (see ``infra/data/README.md``).
"""

from __future__ import annotations

from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import CheckConstraint, Index, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.db.types import enum_column
from app.models.enums import PoiKind


class Poi(Base, TimestampMixin):
    """One sensitive place.

    Attributes:
        kind: School, hospital or market.
        name_en: Name in English, as the corporation records it.
        name_kn: Name in Kannada; names are not translated on the fly.
        location: ``geography(Point, 4326)``, so distances are metres.
    """

    __tablename__ = "pois"
    __table_args__ = (
        CheckConstraint("length(btrim(name_en)) > 0", name="name_en_not_blank"),
        CheckConstraint("length(btrim(name_kn)) > 0", name="name_kn_not_blank"),
        # The loader upserts on this pair, so re-running it corrects a location
        # instead of duplicating a facility.
        UniqueConstraint("kind", "name_en", name="uq_pois_kind_name"),
        Index("ix_pois_location", "location", postgresql_using="gist"),
        Index("ix_pois_kind", "kind"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[PoiKind] = mapped_column(enum_column(PoiKind, "poi_kind"), nullable=False)
    name_en: Mapped[str] = mapped_column(Text, nullable=False)
    name_kn: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[Any] = mapped_column(
        Geography(geometry_type="POINT", srid=4326, spatial_index=False), nullable=False
    )

    def __repr__(self) -> str:
        """Return a debugging representation without the geometry payload."""
        return f"Poi(id={self.id!r}, kind={self.kind!r})"
