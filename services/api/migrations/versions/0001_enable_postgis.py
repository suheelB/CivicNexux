"""Enable the PostGIS extension.

The container image ships PostGIS, but the extension must be created inside the
database. Doing it here means `alembic upgrade head` is enough: no manual step,
and a fresh database reaches the same state as an existing one.

Ward polygons and the geofence check come in a later chunk; this migration only
makes the `geometry`/`geography` types and `ST_Contains` available.

Revision ID: 0001_enable_postgis
Revises:
Create Date: 2026-11-29
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0001_enable_postgis"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the PostGIS extension if it is not there yet."""
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")


def downgrade() -> None:
    """Drop PostGIS, unless this database brought its own copy.

    The ``postgis/postgis`` image enables PostGIS when it initialises a database,
    together with the ``postgis_topology`` and ``postgis_tiger_geocoder``
    extensions. In a database like that the extension pre-dates this migration:
    dropping it would fail (those extensions depend on it) or cascade into
    objects the image owns. So the migration only removes an extension it can
    call its own; either way ``alembic downgrade base`` succeeds and the schema
    returns to its pre-chunk-1 state.
    """
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1
                FROM pg_extension
                WHERE extname IN ('postgis_topology', 'postgis_tiger_geocoder')
            ) THEN
                DROP EXTENSION IF EXISTS postgis;
            END IF;
        END
        $$;
        """
    )
