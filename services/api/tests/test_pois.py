"""The POI loader and the proximity query severity depends on."""

from __future__ import annotations

from pathlib import Path

import pytest
from app.models.enums import PoiKind
from app.pois.loader import (
    PoiFeature,
    PoiFileError,
    load_poi_features,
    nearest_poi_distances,
    upsert_pois,
)
from sqlalchemy.orm import Session

SAMPLE = Path(__file__).resolve().parents[3] / "infra" / "data" / "davanagere_pois.geojson"


def write(tmp_path: Path, payload: str) -> Path:
    """Write a GeoJSON file and return its path."""
    path = tmp_path / "pois.geojson"
    path.write_text(payload, encoding="utf-8")
    return path


def test_the_sample_file_parses() -> None:
    features = load_poi_features(SAMPLE)

    assert len(features) >= 5
    assert {feature.kind for feature in features} == {
        PoiKind.SCHOOL,
        PoiKind.HOSPITAL,
        PoiKind.MARKET,
    }
    for feature in features:
        assert feature.name_en.strip()
        assert any(ord(character) > 0x0C80 for character in feature.name_kn)


def test_unknown_kind_is_refused(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        '{"type": "FeatureCollection", "features": [{"type": "Feature", '
        '"properties": {"kind": "temple", "name_en": "X", "name_kn": "ವೈ"}, '
        '"geometry": {"type": "Point", "coordinates": [75.9, 14.4]}}]}',
    )

    with pytest.raises(PoiFileError, match="unknown kind"):
        load_poi_features(path)


def test_duplicate_facility_is_refused(tmp_path: Path) -> None:
    feature = (
        '{"type": "Feature", "properties": {"kind": "school", "name_en": "X", '
        '"name_kn": "ವೈ"}, "geometry": {"type": "Point", "coordinates": [75.9, 14.4]}}'
    )
    path = write(tmp_path, f'{{"type": "FeatureCollection", "features": [{feature}, {feature}]}}')

    with pytest.raises(PoiFileError, match="appears twice"):
        load_poi_features(path)


def test_non_point_geometry_is_refused(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        '{"type": "FeatureCollection", "features": [{"type": "Feature", '
        '"properties": {"kind": "market", "name_en": "X", "name_kn": "ವೈ"}, '
        '"geometry": {"type": "Polygon", "coordinates": []}}]}',
    )

    with pytest.raises(PoiFileError, match="must be a Point"):
        load_poi_features(path)


def test_missing_file_is_refused() -> None:
    with pytest.raises(PoiFileError, match="not found"):
        load_poi_features(Path("does/not/exist.geojson"))


def test_nearest_distances_are_measured_in_metres(db_session: Session) -> None:
    upsert_pois(
        db_session,
        [
            PoiFeature(PoiKind.SCHOOL, "School A", "ಶಾಲೆ ಎ", 75.9200, 14.4602),
            PoiFeature(PoiKind.HOSPITAL, "Hospital A", "ಆಸ್ಪತ್ರೆ ಎ", 75.9210, 14.4600),
        ],
    )
    db_session.flush()

    distances = nearest_poi_distances(db_session, latitude=14.4600, longitude=75.9200)

    # 0.0002 degrees of latitude is about 22 m; 0.001 of longitude about 107 m.
    assert distances[PoiKind.SCHOOL] == pytest.approx(22.0, abs=2.0)
    assert distances[PoiKind.HOSPITAL] == pytest.approx(107.0, abs=4.0)
    assert PoiKind.MARKET not in distances


def test_facilities_beyond_the_radius_are_ignored(db_session: Session) -> None:
    upsert_pois(
        db_session,
        [PoiFeature(PoiKind.MARKET, "Far Market", "ದೂರದ ಸಂತೆ", 75.9200, 14.4700)],
    )
    db_session.flush()

    distances = nearest_poi_distances(db_session, latitude=14.4600, longitude=75.9200)

    assert distances == {}


def test_upsert_updates_a_moved_facility(db_session: Session) -> None:
    upsert_pois(db_session, [PoiFeature(PoiKind.SCHOOL, "Moved School", "ಶಾಲೆ", 75.9200, 14.4600)])
    db_session.flush()
    upsert_pois(db_session, [PoiFeature(PoiKind.SCHOOL, "Moved School", "ಶಾಲೆ", 75.9200, 14.4603)])
    db_session.flush()

    distances = nearest_poi_distances(db_session, latitude=14.4603, longitude=75.9200)

    assert distances[PoiKind.SCHOOL] == pytest.approx(0.0, abs=1.0)


def test_coordinates_outside_wgs84_are_refused(db_session: Session) -> None:
    with pytest.raises(ValueError, match="WGS84"):
        nearest_poi_distances(db_session, latitude=91.0, longitude=75.9)
