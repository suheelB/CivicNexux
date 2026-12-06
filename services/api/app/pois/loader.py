"""Load points of interest and measure how far a complaint is from each kind.

Two jobs, both small:

* :func:`load_poi_features` / :func:`upsert_pois` - read the corporation's
  facility list from a GeoJSON file and keep ``pois`` in step with it.
* :func:`nearest_poi_distances` - one query per complaint, returning the distance
  in metres to the nearest school, hospital and market within a radius.

The query is scoped by kind and bounded by ``ST_DWithin`` so PostGIS uses the GiST
index and never sorts the whole city. Only the kinds present within the radius come
back; a missing kind means "none nearby", which the severity model treats as zero
points, exactly like an unknown distance.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import cast, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.enums import PoiKind
from app.models.poi import Poi

#: How far the severity model cares about. 300 m is the scoring model's zero point;
#: asking for anything further would only add rows nobody reads.
DEFAULT_RADIUS_M = 300


class PoiFileError(ValueError):
    """Raised when a POI GeoJSON file cannot be used."""


@dataclass(frozen=True, slots=True)
class PoiFeature:
    """One validated facility read from the GeoJSON file.

    Attributes:
        kind: School, hospital or market.
        name_en: Name in English.
        name_kn: Name in Kannada.
        longitude: WGS84 longitude.
        latitude: WGS84 latitude.
    """

    kind: PoiKind
    name_en: str
    name_kn: str
    longitude: float
    latitude: float


def _require_text(properties: Mapping[str, Any], key: str, index: int) -> str:
    """Return a non-blank string property or raise ``PoiFileError``."""
    value = properties.get(key)
    if not isinstance(value, str) or not value.strip():
        raise PoiFileError(f"feature {index}: property '{key}' must be a non-blank string")
    return value.strip()


def _coordinate(value: Any, name: str, index: int, limit: float) -> float:
    """Return one coordinate, refusing non-numbers and out-of-range values."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PoiFileError(f"feature {index}: coordinate {name} must be a number")
    number = float(value)
    if not math.isfinite(number) or abs(number) > limit:
        raise PoiFileError(f"feature {index}: coordinate {name} is outside the valid range")
    return number


def load_poi_features(path: Path) -> list[PoiFeature]:
    """Read and validate a POI GeoJSON file.

    Expected feature properties::

        {"kind": "school", "name_en": "Govt. Primary School",
         "name_kn": "ಸರ್ಕಾರಿ ಪ್ರಾಥಮಿಕ ಶಾಲೆ"}

    Args:
        path: Path to a GeoJSON ``FeatureCollection`` of ``Point`` features.

    Returns:
        list[PoiFeature]: One entry per feature.

    Raises:
        PoiFileError: The file is missing, is not a FeatureCollection, or a feature
            has an unknown kind, a missing name or a coordinate outside WGS84.
    """
    if not path.is_file():
        raise PoiFileError(f"POI file not found: {path}")

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:  # pragma: no cover - message shape
        raise PoiFileError(f"{path} is not valid JSON: {exc}") from exc

    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
        raise PoiFileError(f"{path} must contain a GeoJSON FeatureCollection")

    raw_features = payload.get("features")
    if not isinstance(raw_features, list) or not raw_features:
        raise PoiFileError(f"{path} contains no features")

    known = {kind.value: kind for kind in PoiKind}
    features: list[PoiFeature] = []
    seen: set[tuple[PoiKind, str]] = set()
    for index, raw in enumerate(raw_features):
        if not isinstance(raw, dict):
            raise PoiFileError(f"feature {index}: must be an object")
        properties = raw.get("properties")
        geometry = raw.get("geometry")
        if not isinstance(properties, dict):
            raise PoiFileError(f"feature {index}: missing 'properties'")
        if not isinstance(geometry, dict) or geometry.get("type") != "Point":
            raise PoiFileError(f"feature {index}: geometry must be a Point")

        kind_value = _require_text(properties, "kind", index)
        if kind_value not in known:
            raise PoiFileError(
                f"feature {index}: unknown kind {kind_value!r}; expected one of {sorted(known)}"
            )
        coordinates = geometry.get("coordinates")
        if not isinstance(coordinates, list) or len(coordinates) < 2:
            raise PoiFileError(f"feature {index}: Point coordinates must be [longitude, latitude]")
        longitude = _coordinate(coordinates[0], "longitude", index, 180.0)
        latitude = _coordinate(coordinates[1], "latitude", index, 90.0)

        name_en = _require_text(properties, "name_en", index)
        kind = known[kind_value]
        if (kind, name_en) in seen:
            raise PoiFileError(f"feature {index}: {kind_value} {name_en!r} appears twice")
        seen.add((kind, name_en))

        features.append(
            PoiFeature(
                kind=kind,
                name_en=name_en,
                name_kn=_require_text(properties, "name_kn", index),
                longitude=longitude,
                latitude=latitude,
            )
        )
    return features


def upsert_pois(session: Session, features: Sequence[PoiFeature]) -> int:
    """Insert or move facilities, keyed on ``(kind, name_en)``.

    Re-running the loader with a corrected file updates a facility's location in
    place instead of creating a second row for the same school.

    Args:
        session: Open session; the caller commits.
        features: Parsed features.

    Returns:
        int: Number of rows written.
    """
    if not features:
        return 0

    statement = pg_insert(Poi).values(
        [
            {
                "kind": feature.kind,
                "name_en": feature.name_en,
                "name_kn": feature.name_kn,
                "location": func.ST_SetSRID(
                    func.ST_MakePoint(feature.longitude, feature.latitude), 4326
                ),
            }
            for feature in features
        ]
    )
    statement = statement.on_conflict_do_update(
        index_elements=[Poi.kind, Poi.name_en],
        set_={
            "name_kn": statement.excluded.name_kn,
            "location": statement.excluded.location,
            "updated_at": func.now(),
        },
    )
    session.execute(statement)
    return len(features)


def nearest_poi_distances(
    session: Session,
    *,
    latitude: float,
    longitude: float,
    radius_m: int = DEFAULT_RADIUS_M,
) -> dict[PoiKind, float]:
    """Return the distance in metres to the nearest facility of each kind.

    Args:
        session: Open session.
        latitude: WGS84 latitude of the complaint.
        longitude: WGS84 longitude of the complaint.
        radius_m: How far to look; facilities further away are not returned.

    Returns:
        dict[PoiKind, float]: Distance per kind present within ``radius_m``.

    Raises:
        ValueError: The coordinate is not a plausible WGS84 point.
    """
    if not -180.0 <= longitude <= 180.0 or not -90.0 <= latitude <= 90.0:
        raise ValueError("coordinate is outside the WGS84 range")

    point = cast(func.ST_SetSRID(func.ST_MakePoint(longitude, latitude), 4326), Geography)
    rows = session.execute(
        select(Poi.kind, func.min(func.ST_Distance(Poi.location, point)).label("distance_m"))
        .where(func.ST_DWithin(Poi.location, point, radius_m))
        .group_by(Poi.kind)
    ).all()
    return {PoiKind(row[0]): float(row[1]) for row in rows}
