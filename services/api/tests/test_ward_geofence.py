"""Geofence tests: the point-in-ward query that rejects complaints outside Davanagere."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from app.wards.loader import load_ward_features, upsert_wards, ward_id_for_point
from sqlalchemy.orm import Session

SAMPLE_WARDS = Path(__file__).resolve().parents[3] / "infra" / "data" / "davanagere_wards.geojson"


@pytest.fixture()
def ward_ids(db_session: Session) -> Iterator[dict[int, int]]:
    """Load the three sample wards and map ward number to database id."""
    upsert_wards(db_session, load_ward_features(SAMPLE_WARDS))
    db_session.flush()
    from app.models.ward import Ward  # local import keeps the fixture cheap

    ids = {
        ward.ward_number: ward.id
        for ward in db_session.query(Ward).order_by(Ward.ward_number).all()
    }
    assert sorted(ids) == [1, 2, 3]
    yield ids


def test_point_inside_the_first_ward(db_session: Session, ward_ids: dict[int, int]) -> None:
    assert ward_id_for_point(db_session, 75.9200, 14.4600) == ward_ids[1]


def test_point_inside_the_eastern_ward(db_session: Session, ward_ids: dict[int, int]) -> None:
    assert ward_id_for_point(db_session, 75.9300, 14.4600) == ward_ids[2]


def test_point_inside_the_northern_ward(db_session: Session, ward_ids: dict[int, int]) -> None:
    assert ward_id_for_point(db_session, 75.9200, 14.4700) == ward_ids[3]


def test_point_on_a_shared_boundary_is_covered(
    db_session: Session, ward_ids: dict[int, int]
) -> None:
    """ST_Covers counts a point on the edge; the lowest ward number wins."""
    assert ward_id_for_point(db_session, 75.9250, 14.4600) == ward_ids[1]


@pytest.mark.parametrize(
    ("longitude", "latitude"),
    [
        (77.5946, 12.9716),  # Bengaluru: outside Davanagere entirely
        (75.9000, 14.4600),  # just west of the sample wards
        (76.5000, 15.5000),  # far north-east
    ],
)
def test_point_outside_every_ward_is_rejected(
    db_session: Session, ward_ids: dict[int, int], longitude: float, latitude: float
) -> None:
    assert ward_id_for_point(db_session, longitude, latitude) is None


def test_empty_ward_table_returns_none(db_session: Session) -> None:
    assert ward_id_for_point(db_session, 75.9200, 14.4600) is None


@pytest.mark.parametrize(("longitude", "latitude"), [(181.0, 14.46), (75.92, -91.0)])
def test_impossible_coordinates_raise(
    db_session: Session, longitude: float, latitude: float
) -> None:
    with pytest.raises(ValueError, match="WGS84"):
        ward_id_for_point(db_session, longitude, latitude)
