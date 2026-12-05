"""Load ward boundaries from a GeoJSON FeatureCollection.

The input file is the corporation's ward map converted to GeoJSON in EPSG:4326
(see ``infra/data/README.md``). Parsing is separated from database writes so the
file format can be tested without PostgreSQL.

Expected feature properties::

    {"ward_number": 1, "code": "W01", "name_en": "Gandhi Nagar",
     "name_kn": "ಗಾಂಧಿ ನಗರ"}

``code`` is optional and derived as ``W<ward_number:02d>`` when missing.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.ward import Ward

MIN_WARD_NUMBER = 1
MAX_WARD_NUMBER = 45


class WardFileError(ValueError):
    """Raised when a ward GeoJSON file cannot be used."""


@dataclass(frozen=True, slots=True)
class WardFeature:
    """One validated ward read from the GeoJSON file.

    Attributes:
        ward_number: Official ward number, 1-45.
        code: Short stable code, for example ``W01``.
        name_en: Ward name in English.
        name_kn: Ward name in Kannada.
        geometry: GeoJSON ``MultiPolygon`` mapping, EPSG:4326.
    """

    ward_number: int
    code: str
    name_en: str
    name_kn: str
    geometry: dict[str, Any]


def _require_text(properties: Mapping[str, Any], key: str, index: int) -> str:
    """Return a non-blank string property or raise ``WardFileError``."""
    value = properties.get(key)
    if not isinstance(value, str) or not value.strip():
        raise WardFileError(f"feature {index}: property '{key}' must be a non-blank string")
    return value.strip()


def _as_multipolygon(geometry: Mapping[str, Any], index: int) -> dict[str, Any]:
    """Return ``geometry`` as a MultiPolygon, wrapping a single Polygon.

    Args:
        geometry: GeoJSON geometry mapping.
        index: Feature index, used in error messages.

    Returns:
        dict: A GeoJSON ``MultiPolygon`` geometry.
    """
    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates")
    if geometry_type == "MultiPolygon":
        return {"type": "MultiPolygon", "coordinates": coordinates}
    if geometry_type == "Polygon":
        return {"type": "MultiPolygon", "coordinates": [coordinates]}
    raise WardFileError(
        f"feature {index}: geometry must be Polygon or MultiPolygon, got {geometry_type!r}"
    )


def load_ward_features(path: Path) -> list[WardFeature]:
    """Read and validate a ward GeoJSON file.

    Args:
        path: Path to a GeoJSON ``FeatureCollection``.

    Returns:
        list[WardFeature]: One entry per feature, ordered by ward number.

    Raises:
        WardFileError: The file is missing, is not a FeatureCollection, or a
            feature is missing properties, has an unsupported geometry, repeats a
            ward number, or is outside 1-45.
    """
    if not path.is_file():
        raise WardFileError(f"ward file not found: {path}")

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:  # pragma: no cover - message shape
        raise WardFileError(f"{path} is not valid JSON: {exc}") from exc

    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
        raise WardFileError(f"{path} must contain a GeoJSON FeatureCollection")

    raw_features = payload.get("features")
    if not isinstance(raw_features, list) or not raw_features:
        raise WardFileError(f"{path} contains no features")

    seen: set[int] = set()
    features: list[WardFeature] = []
    for index, raw in enumerate(raw_features):
        if not isinstance(raw, dict):
            raise WardFileError(f"feature {index}: must be an object")
        properties = raw.get("properties")
        geometry = raw.get("geometry")
        if not isinstance(properties, dict):
            raise WardFileError(f"feature {index}: missing 'properties'")
        if not isinstance(geometry, dict):
            raise WardFileError(f"feature {index}: missing 'geometry'")

        ward_number = properties.get("ward_number")
        if isinstance(ward_number, str) and ward_number.strip().isdigit():
            ward_number = int(ward_number.strip())
        if not isinstance(ward_number, int) or isinstance(ward_number, bool):
            raise WardFileError(f"feature {index}: 'ward_number' must be an integer")
        if not MIN_WARD_NUMBER <= ward_number <= MAX_WARD_NUMBER:
            raise WardFileError(
                f"feature {index}: ward_number {ward_number} is outside "
                f"{MIN_WARD_NUMBER}-{MAX_WARD_NUMBER}"
            )
        if ward_number in seen:
            raise WardFileError(f"feature {index}: ward_number {ward_number} appears twice")
        seen.add(ward_number)

        code = properties.get("code")
        if not isinstance(code, str) or not code.strip():
            code = f"W{ward_number:02d}"

        features.append(
            WardFeature(
                ward_number=ward_number,
                code=code.strip()[:8],
                name_en=_require_text(properties, "name_en", index),
                name_kn=_require_text(properties, "name_kn", index),
                geometry=_as_multipolygon(geometry, index),
            )
        )

    features.sort(key=lambda feature: feature.ward_number)
    return features


def _geometry_sql(geometry: Mapping[str, Any]) -> Any:
    """Return the SQL expression that builds a ward geometry from GeoJSON."""
    return func.ST_Multi(func.ST_SetSRID(func.ST_GeomFromGeoJSON(json.dumps(geometry)), 4326))


def validate_geometries(session: Session, features: Iterable[WardFeature]) -> None:
    """Check every geometry with PostGIS before anything is written.

    Args:
        session: Open session (read-only for this call).
        features: Parsed ward features.

    Raises:
        WardFileError: A geometry is invalid or is not a MultiPolygon.
    """
    for feature in features:
        row = session.execute(
            select(
                func.ST_IsValid(_geometry_sql(feature.geometry)),
                func.GeometryType(_geometry_sql(feature.geometry)),
            )
        ).one()
        is_valid, geometry_type = row
        if not is_valid:
            raise WardFileError(
                f"ward {feature.ward_number}: geometry is invalid "
                "(run ST_MakeValid or fix the source file)"
            )
        if geometry_type != "MULTIPOLYGON":
            raise WardFileError(
                f"ward {feature.ward_number}: expected MULTIPOLYGON, got {geometry_type}"
            )


def upsert_wards(session: Session, features: Sequence[WardFeature]) -> int:
    """Insert or update wards, keyed on the official ward number.

    Re-running the loader with a newer file updates names and boundaries in place
    and leaves anything else (officers, complaints) attached to the same rows.

    Args:
        session: Open session; the caller commits.
        features: Parsed ward features, already validated.

    Returns:
        int: Number of wards written.
    """
    if not features:
        return 0

    statement = pg_insert(Ward).values(
        [
            {
                "ward_number": feature.ward_number,
                "code": feature.code,
                "name_en": feature.name_en,
                "name_kn": feature.name_kn,
                "geom": _geometry_sql(feature.geometry),
            }
            for feature in features
        ]
    )
    statement = statement.on_conflict_do_update(
        index_elements=[Ward.ward_number],
        set_={
            "code": statement.excluded.code,
            "name_en": statement.excluded.name_en,
            "name_kn": statement.excluded.name_kn,
            "geom": statement.excluded.geom,
            "updated_at": func.now(),
        },
    )
    session.execute(statement)
    return len(features)


def ward_id_for_point(session: Session, longitude: float, latitude: float) -> int | None:
    """Return the ward containing a coordinate, or ``None`` when outside the city.

    This is the geofence: a complaint whose point matches no ward is rejected.

    Args:
        session: Open session.
        longitude: WGS84 longitude.
        latitude: WGS84 latitude.

    Returns:
        int | None: ``wards.id`` of the containing ward.

    Raises:
        ValueError: The coordinate is not a plausible WGS84 point.
    """
    if not -180.0 <= longitude <= 180.0 or not -90.0 <= latitude <= 90.0:
        raise ValueError("coordinate is outside the WGS84 range")

    point = func.ST_SetSRID(func.ST_MakePoint(longitude, latitude), 4326)
    return session.execute(
        select(Ward.id).where(func.ST_Covers(Ward.geom, point)).order_by(Ward.ward_number).limit(1)
    ).scalar_one_or_none()
