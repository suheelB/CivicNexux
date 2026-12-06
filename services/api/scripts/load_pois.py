#!/usr/bin/env python
"""Load schools, hospitals and markets from GeoJSON into the ``pois`` table.

Usage::

    python scripts/load_pois.py                       # infra/data/davanagere_pois.geojson
    python scripts/load_pois.py --geojson path/to/pois.geojson
    python scripts/load_pois.py --dry-run             # parse only, write nothing

Inside the dev stack: ``docker compose run --rm api python scripts/load_pois.py``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# `python scripts/load_pois.py` puts scripts/ on sys.path, not the service root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import create_db_engine, create_session_factory
from app.pois.loader import PoiFileError, load_poi_features, upsert_pois
from sqlalchemy.exc import SQLAlchemyError

SERVICE_ROOT = Path(__file__).resolve().parents[1]
# On the host the service sits in <repo>/services/api; in the api container the
# code is mounted flat at /app, so the repository root may not exist at all.
REPO_ROOT = SERVICE_ROOT.parents[1] if len(SERVICE_ROOT.parents) > 1 else SERVICE_ROOT
# The dev stack mounts infra/data read-only at /data, which is the fallback.
GEOJSON_CANDIDATES = (
    REPO_ROOT / "infra" / "data" / "davanagere_pois.geojson",
    Path("/data/davanagere_pois.geojson"),
)


def default_geojson() -> Path:
    """Return the first POI file that exists in this environment."""
    for candidate in GEOJSON_CANDIDATES:
        if candidate.is_file():
            return candidate
    return GEOJSON_CANDIDATES[0]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Load points of interest from GeoJSON.")
    parser.add_argument(
        "--geojson",
        type=Path,
        default=default_geojson(),
        help=f"POI FeatureCollection (default: {default_geojson()})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="parse the file and roll back instead of saving",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the loader and return a process exit code."""
    args = parse_args(argv)
    try:
        features = load_poi_features(args.geojson)
    except PoiFileError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"parsed {len(features)} point(s) of interest from {args.geojson}")

    engine = create_db_engine()
    session_factory = create_session_factory(engine)
    try:
        with session_factory() as session:
            written = upsert_pois(session, features)
            if args.dry_run:
                session.rollback()
                print(f"dry run: {written} point(s) validated, nothing written")
            else:
                session.commit()
                print(f"loaded {written} point(s) of interest")
    except SQLAlchemyError as exc:
        # The message carries the SQLSTATE and constraint name, no PII.
        print(f"database error: {exc}", file=sys.stderr)
        return 2
    finally:
        engine.dispose()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
