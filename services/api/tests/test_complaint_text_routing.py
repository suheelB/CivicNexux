"""Addressed to the right department: routing by category, database first."""

from __future__ import annotations

import pytest
from app.complaint_text.routing import (
    CATEGORY_DEPARTMENT,
    DEFAULT_CONTACTS,
    DepartmentContact,
    UnroutedCategory,
    default_contact,
    department_contact_for_category,
    department_for,
)
from app.models.enums import ComplaintCategory
from sqlalchemy.orm import Session


def test_each_letter_category_has_its_own_department() -> None:
    assert department_for(ComplaintCategory.POTHOLE) == "roads"
    assert department_for(ComplaintCategory.GARBAGE) == "health_sanitation"
    assert department_for(ComplaintCategory.DRAINAGE) == "drainage"


def test_categories_without_a_letter_are_refused_rather_than_guessed() -> None:
    for category in (
        ComplaintCategory.ROAD_DAMAGE,
        ComplaintCategory.WATER_LOGGING,
        ComplaintCategory.OTHER,
    ):
        assert category not in CATEGORY_DEPARTMENT
        with pytest.raises(UnroutedCategory, match="no complaint letter exists"):
            department_for(category)


def test_unrouted_error_names_the_supported_categories() -> None:
    with pytest.raises(UnroutedCategory) as raised:
        default_contact(ComplaintCategory.OTHER)
    assert "drainage" in str(raised.value)
    assert "garbage" in str(raised.value)


def test_each_contact_is_bilingual_and_has_a_mailbox() -> None:
    for contact in DEFAULT_CONTACTS.values():
        assert contact.name_en
        assert contact.name_kn
        assert contact.contact_email.endswith("@davanagerecity.example")


def test_without_a_session_the_built_in_contact_is_used() -> None:
    contact = department_contact_for_category(None, ComplaintCategory.GARBAGE)
    assert contact == DEFAULT_CONTACTS["health_sanitation"]


def test_the_database_row_wins_when_it_exists(db_session: Session) -> None:
    """The seeded departments must match the mirror, or letters name the wrong desk."""
    for category in CATEGORY_DEPARTMENT:
        seeded = department_contact_for_category(db_session, category)
        mirrored = default_contact(category)
        assert isinstance(seeded, DepartmentContact)
        assert seeded == mirrored, f"{category} drifted from migration 0003"


def test_a_database_without_departments_falls_back(db_session: Session) -> None:
    from sqlalchemy import text

    db_session.execute(text("DELETE FROM departments WHERE code = 'drainage'"))
    contact = department_contact_for_category(db_session, ComplaintCategory.DRAINAGE)
    assert contact == DEFAULT_CONTACTS["drainage"]
