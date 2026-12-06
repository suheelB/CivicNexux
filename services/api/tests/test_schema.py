"""Schema tests: tables, indexes, seed data and the constraints that protect it."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

EXPECTED_TABLES = {
    "wards",
    "departments",
    "users",
    "officers",
    "complaints",
    "events",
    "dispatch_log",
    "severity_overrides",
    "sla_rules",
    "otp_challenges",
    "refresh_tokens",
    "consents",
    "pois",
    "routing_rules",
}


def _table_names(session: Session) -> set[str]:
    rows: list[str] = list(
        session.execute(
            text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
            )
        ).scalars()
    )
    names: set[str] = {str(name) for name in rows}
    return names


def _index_definitions(session: Session, table: str) -> dict[str, str]:
    rows = session.execute(
        text(
            "SELECT indexname, indexdef FROM pg_indexes "
            "WHERE schemaname = 'public' AND tablename = :table"
        ),
        {"table": table},
    ).all()
    indexes: dict[str, str] = {str(name): str(definition) for name, definition in rows}
    return indexes


def test_every_chunk_one_table_exists(db_session: Session) -> None:
    assert _table_names(db_session) >= EXPECTED_TABLES


def test_wards_have_a_gist_index_on_the_boundary(db_session: Session) -> None:
    index = _index_definitions(db_session, "wards")["ix_wards_geom"]
    assert "USING gist" in index


def test_complaints_have_gist_and_btree_indexes(db_session: Session) -> None:
    indexes = _index_definitions(db_session, "complaints")
    assert "USING gist" in indexes["ix_complaints_location"]
    for name in ("ix_complaints_status", "ix_complaints_ward_id", "ix_complaints_created_at"):
        assert "btree" in indexes[name].lower()


def test_ward_geometry_is_multipolygon_geography_is_point(db_session: Session) -> None:
    rows = db_session.execute(
        text(
            "SELECT table_name, column_name, udt_name "
            "FROM information_schema.columns "
            "WHERE (table_name, column_name) IN "
            "(('wards', 'geom'), ('complaints', 'location'))"
        )
    ).all()
    column_types: dict[tuple[str, str], str] = {
        (str(table), str(column)): str(udt) for table, column, udt in rows
    }
    assert column_types[("wards", "geom")] == "geometry"
    assert column_types[("complaints", "location")] == "geography"


def test_complaint_location_is_srid_4326(db_session: Session) -> None:
    """``complaints.location`` is geography, so it appears in geography_columns."""
    srid = db_session.execute(
        text(
            "SELECT srid FROM geography_columns "
            "WHERE f_table_name = 'complaints' AND f_geography_column = 'location'"
        )
    ).scalar()
    assert srid == 4326

    ward_srid = db_session.execute(
        text(
            "SELECT srid FROM geometry_columns "
            "WHERE f_table_name = 'wards' AND f_geometry_column = 'geom'"
        )
    ).scalar()
    assert ward_srid == 4326


def test_user_role_constraint_lists_the_six_roles(db_session: Session) -> None:
    definition: str = db_session.execute(
        text("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = :name"),
        {"name": "ck_users_user_role"},
    ).scalar_one()

    for role in (
        "citizen",
        "ward_engineer",
        "sanitation_officer",
        "drainage_officer",
        "commissioner",
        "super_admin",
    ):
        assert role in definition


def test_users_may_omit_the_phone_hash_for_staff(db_session: Session) -> None:
    """Staff accounts are created from an email, so phone_hash is nullable."""
    is_nullable = db_session.execute(
        text(
            "SELECT is_nullable FROM information_schema.columns "
            "WHERE table_name = 'users' AND column_name = 'phone_hash'"
        )
    ).scalar()
    assert is_nullable == "YES"

    db_session.execute(
        text(
            "INSERT INTO users (email, role, password_hash) "
            "VALUES ('officer@davanagerecity.example', 'ward_engineer', 'x')"
        )
    )
    assert db_session.execute(text("SELECT count(*) FROM users")).scalar() == 1


def test_consent_rows_are_unique_per_version(db_session: Session) -> None:
    db_session.execute(
        text("INSERT INTO users (phone_hash, role) VALUES (repeat('d', 64), 'citizen')")
    )
    user_id: int = db_session.execute(text("SELECT id FROM users")).scalar_one()
    insert = text(
        "INSERT INTO consents (user_id, consent_version, locale) "
        "VALUES (:user_id, '2026-12-dpdp-v1', 'kn')"
    )

    db_session.execute(insert, {"user_id": user_id})
    with pytest.raises(IntegrityError):
        db_session.execute(insert, {"user_id": user_id})
        db_session.flush()


def test_departments_are_seeded_with_kannada_names(db_session: Session) -> None:
    rows = db_session.execute(
        text("SELECT code, name_en, name_kn, categories FROM departments ORDER BY code")
    ).all()
    assert [row.code for row in rows] == ["drainage", "health_sanitation", "roads"]
    for row in rows:
        assert row.name_en.strip()
        assert row.name_kn.strip()
        assert row.categories, f"{row.code} must own at least one category"


def test_pothole_is_routed_to_roads(db_session: Session) -> None:
    categories: list[str] = db_session.execute(
        text("SELECT categories FROM departments WHERE code = 'roads'")
    ).scalar_one()
    assert "pothole" in categories


def test_department_email_format_is_enforced(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO departments (code, name_en, name_kn, categories, contact_email) "
                "VALUES ('bad', 'Bad', 'ಕೆಟ್ಟ', '{}', 'not-an-email')"
            )
        )
        db_session.flush()


def test_ai_score_must_be_between_0_and_100(db_session: Session) -> None:
    db_session.execute(
        text("INSERT INTO users (phone_hash, role) VALUES (repeat('a', 64), 'citizen')")
    )
    user_id: int = db_session.execute(text("SELECT id FROM users")).scalar_one()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO complaints (user_id, location, category, ai_score) VALUES "
                "(:user_id, ST_SetSRID(ST_MakePoint(75.92, 14.46), 4326)::geography, "
                "'pothole', 101)"
            ),
            {"user_id": user_id},
        )
        db_session.flush()


def test_unknown_category_is_rejected(db_session: Session) -> None:
    db_session.execute(
        text("INSERT INTO users (phone_hash, role) VALUES (repeat('b', 64), 'citizen')")
    )
    user_id: int = db_session.execute(text("SELECT id FROM users")).scalar_one()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO complaints (user_id, location, category) VALUES "
                "(:user_id, ST_SetSRID(ST_MakePoint(75.92, 14.46), 4326)::geography, "
                "'vandalism')"
            ),
            {"user_id": user_id},
        )
        db_session.flush()


def test_pois_store_geography_with_a_gist_index(db_session: Session) -> None:
    assert "USING gist" in _index_definitions(db_session, "pois")["ix_pois_location"]
    udt: str = db_session.execute(
        text(
            "SELECT udt_name FROM information_schema.columns "
            "WHERE table_name = 'pois' AND column_name = 'location'"
        )
    ).scalar_one()
    assert udt == "geography"

    db_session.execute(
        text(
            "INSERT INTO pois (kind, name_en, name_kn, location) VALUES "
            "('school', 'Test School', 'ಪರೀಕ್ಷಾ ಶಾಲೆ', "
            "ST_SetSRID(ST_MakePoint(75.92, 14.46), 4326)::geography)"
        )
    )
    assert db_session.execute(text("SELECT count(*) FROM pois")).scalar() == 1


def test_unknown_poi_kind_is_rejected(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO pois (kind, name_en, name_kn, location) VALUES "
                "('temple', 'X', 'ವೈ', "
                "ST_SetSRID(ST_MakePoint(75.92, 14.46), 4326)::geography)"
            )
        )
        db_session.flush()


def test_ai_analysis_defaults_to_an_empty_object(db_session: Session) -> None:
    db_session.execute(
        text("INSERT INTO users (phone_hash, role) VALUES (repeat('e', 64), 'citizen')")
    )
    user_id: int = db_session.execute(text("SELECT id FROM users")).scalar_one()
    db_session.execute(
        text(
            "INSERT INTO complaints (user_id, location, category) VALUES "
            "(:user_id, ST_SetSRID(ST_MakePoint(75.92, 14.46), 4326)::geography, 'garbage')"
        ),
        {"user_id": user_id},
    )

    value: dict[str, Any] = db_session.execute(
        text("SELECT ai_analysis FROM complaints WHERE user_id = :user_id"),
        {"user_id": user_id},
    ).scalar_one()
    assert value == {}


def test_event_types_include_the_ai_outcomes(db_session: Session) -> None:
    definition: str = db_session.execute(
        text("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = :name"),
        {"name": "ck_events_event_type"},
    ).scalar_one()

    for value in (
        "created",
        "ai_analyzed",
        "ai_fallback",
        "routed",
        "dispatch_failed",
        "sla_warning",
        "sla_breached",
    ):
        assert value in definition


def test_status_constraint_accepts_forwarded_and_reopened(db_session: Session) -> None:
    definition: str = db_session.execute(
        text("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = :name"),
        {"name": "ck_complaints_complaint_status"},
    ).scalar_one()

    for value in ("submitted", "forwarded", "in_progress", "resolved", "reopened"):
        assert value in definition


def test_routing_rules_treat_null_wards_as_duplicates(db_session: Session) -> None:
    """``NULLS NOT DISTINCT``: two catch-all rules for one category cannot coexist."""
    department_id: int = db_session.execute(
        text("SELECT id FROM departments WHERE code = 'roads'")
    ).scalar_one()
    insert = text(
        "INSERT INTO routing_rules (category, department_id) VALUES ('other', :department_id)"
    )
    db_session.execute(insert, {"department_id": department_id})
    with pytest.raises(IntegrityError):
        db_session.execute(insert, {"department_id": department_id})
        db_session.flush()


def test_photo_urls_default_to_an_empty_array(db_session: Session) -> None:
    db_session.execute(
        text("INSERT INTO users (phone_hash, role) VALUES (repeat('c', 64), 'citizen')")
    )
    user_id: int = db_session.execute(text("SELECT id FROM users")).scalar_one()
    db_session.execute(
        text(
            "INSERT INTO complaints (user_id, location, category) VALUES "
            "(:user_id, ST_SetSRID(ST_MakePoint(75.92, 14.46), 4326)::geography, 'garbage')"
        ),
        {"user_id": user_id},
    )
    row = db_session.execute(
        text("SELECT photo_urls, status FROM complaints WHERE user_id = :user_id"),
        {"user_id": user_id},
    ).one()
    assert row.photo_urls == []
    assert row.status == "submitted"
