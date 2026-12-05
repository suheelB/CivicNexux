"""Ward loader tests: file parsing without a database, upsert with one."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from app.wards.loader import (
    WardFileError,
    load_ward_features,
    upsert_wards,
    validate_geometries,
)
from sqlalchemy import text
from sqlalchemy.orm import Session

SAMPLE_WARDS = Path(__file__).resolve().parents[3] / "infra" / "data" / "davanagere_wards.geojson"

SQUARE = {
    "type": "MultiPolygon",
    "coordinates": [
        [[[75.91, 14.45], [75.92, 14.45], [75.92, 14.46], [75.91, 14.46], [75.91, 14.45]]]
    ],
}

BOWTIE = {
    "type": "Polygon",
    "coordinates": [
        [[75.91, 14.45], [75.92, 14.46], [75.92, 14.45], [75.91, 14.46], [75.91, 14.45]]
    ],
}


def write_collection(tmp_path: Path, features: list[dict[str, Any]]) -> Path:
    """Write a GeoJSON FeatureCollection and return its path."""
    path = tmp_path / "wards.geojson"
    path.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8"
    )
    return path


def feature(ward_number: int, **properties: Any) -> dict[str, Any]:
    """Build one feature with sensible defaults."""
    return {
        "type": "Feature",
        "properties": {
            "ward_number": ward_number,
            "name_en": f"Ward {ward_number}",
            "name_kn": f"ವಾರ್ಡ್ {ward_number}",
            **properties,
        },
        "geometry": SQUARE,
    }


def test_sample_file_parses_three_wards() -> None:
    features = load_ward_features(SAMPLE_WARDS)

    assert [story.ward_number for story in features] == [1, 2, 3]
    assert [story.code for story in features] == ["W01", "W02", "W03"]
    assert all(feature.name_kn.strip() for feature in features)
    assert all(feature.geometry["type"] == "MultiPolygon" for feature in features)


def test_ward_number_is_sorted_even_when_the_file_is_not(tmp_path: Path) -> None:
    path = write_collection(tmp_path, [feature(9), feature(2)])

    assert [story.ward_number for story in load_ward_features(path)] == [2, 9]


def test_code_is_derived_when_missing(tmp_path: Path) -> None:
    path = write_collection(tmp_path, [feature(7)])

    assert load_ward_features(path)[0].code == "W07"


def test_single_polygon_is_wrapped_into_a_multipolygon(tmp_path: Path) -> None:
    raw = feature(4)
    raw["geometry"] = {
        "type": "Polygon",
        "coordinates": SQUARE["coordinates"][0],
    }
    path = write_collection(tmp_path, [raw])

    geometry = load_ward_features(path)[0].geometry
    assert geometry["type"] == "MultiPolygon"
    assert len(geometry["coordinates"]) == 1


def test_missing_kannada_name_is_rejected(tmp_path: Path) -> None:
    raw = feature(5)
    del raw["properties"]["name_kn"]
    path = write_collection(tmp_path, [raw])

    with pytest.raises(WardFileError, match="name_kn"):
        load_ward_features(path)


def test_duplicate_ward_numbers_are_rejected(tmp_path: Path) -> None:
    path = write_collection(tmp_path, [feature(3), feature(3)])

    with pytest.raises(WardFileError, match="appears twice"):
        load_ward_features(path)


@pytest.mark.parametrize("ward_number", [0, 46, 99])
def test_ward_numbers_outside_1_to_45_are_rejected(tmp_path: Path, ward_number: int) -> None:
    path = write_collection(tmp_path, [feature(ward_number)])

    with pytest.raises(WardFileError, match="outside 1-45"):
        load_ward_features(path)


def test_a_non_collection_file_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "wards.geojson"
    path.write_text(json.dumps([feature(1)]), encoding="utf-8")

    with pytest.raises(WardFileError, match="FeatureCollection"):
        load_ward_features(path)


def test_missing_file_reports_the_path(tmp_path: Path) -> None:
    with pytest.raises(WardFileError, match="not found"):
        load_ward_features(tmp_path / "nope.geojson")


def test_invalid_polygon_is_refused_before_writing(db_session: Session, tmp_path: Path) -> None:
    raw = feature(6)
    raw["geometry"] = BOWTIE
    path = write_collection(tmp_path, [raw])
    features = load_ward_features(path)

    with pytest.raises(WardFileError, match="invalid"):
        validate_geometries(db_session, features)


def test_upsert_is_idempotent_and_updates_names(db_session: Session) -> None:
    features = load_ward_features(SAMPLE_WARDS)

    assert upsert_wards(db_session, features) == 3
    db_session.flush()
    assert upsert_wards(db_session, features) == 3
    db_session.flush()

    rows = db_session.execute(text("SELECT count(*) FROM wards")).scalar()
    assert rows == 3

    renamed = [
        type(features[0])(
            ward_number=features[0].ward_number,
            code=features[0].code,
            name_en="Gandhi Nagar (renamed)",
            name_kn=features[0].name_kn,
            geometry=features[0].geometry,
        ),
        *features[1:],
    ]
    upsert_wards(db_session, renamed)
    db_session.flush()

    name = db_session.execute(text("SELECT name_en FROM wards WHERE ward_number = 1")).scalar()
    assert name == "Gandhi Nagar (renamed)"
