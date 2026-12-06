"""The facts value object: how a coordinate, date and ward are written."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from app.complaint_text.facts import (
    DESCRIPTION_MISSING_EN,
    DESCRIPTION_MISSING_KN,
    BilingualText,
    ComplaintFacts,
)
from app.models.enums import ComplaintCategory, Severity

from tests.complaint_text_samples import sample_facts


def test_coordinates_print_to_five_decimals() -> None:
    facts = sample_facts()
    assert facts.latitude_text == "14.46450"
    assert facts.longitude_text == "75.92130"
    assert facts.coordinates_text == "14.46450, 75.92130"


def test_coordinates_round_to_five_decimals() -> None:
    assert sample_facts(latitude=14.4645037).latitude_text == "14.46450"
    assert sample_facts(latitude=14.4645060).latitude_text == "14.46451"
    assert sample_facts(longitude=75.0).longitude_text == "75.00000"


def test_maps_link_uses_the_printed_coordinates() -> None:
    assert sample_facts().maps_url == (
        "https://www.google.com/maps/search/?api=1&query=14.46450,75.92130"
    )


def test_report_date_is_indian_standard_time() -> None:
    late_utc = datetime(2026, 12, 4, 20, 0, tzinfo=UTC)
    # 20:00 UTC on 4 December is 01:30 IST on 5 December.
    assert sample_facts(reported_at=late_utc).reported_on == "05-12-2026"


def test_ward_line_carries_number_name_and_code_in_both_languages() -> None:
    facts = sample_facts()
    assert facts.ward_line("en") == "Ward 7 - Vinobha Nagar (W07)"
    assert facts.ward_line("kn") == "ವಾರ್ಡ್ 7 - ವಿನೋಬಾ ನಗರ (W07)"


def test_description_is_trimmed_and_localised_placeholder_is_used_when_missing() -> None:
    padded = sample_facts(description="  Hole near the school.  ")
    assert padded.description_text("en") == "Hole near the school."

    missing = sample_facts(description=None)
    assert missing.description_text("en") == DESCRIPTION_MISSING_EN
    assert missing.description_text("kn") == DESCRIPTION_MISSING_KN


def test_bilingual_text_picks_kannada_for_kannada_tags() -> None:
    text = BilingualText(en="Ward", kn="ವಾರ್ಡ್")
    assert text.for_locale("kn") == "ವಾರ್ಡ್"
    assert text.for_locale("kn-IN") == "ವಾರ್ಡ್"
    assert text.for_locale("en") == "Ward"
    assert text.for_locale("en-GB") == "Ward"


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"complaint_id": 0}, "complaint_id"),
        ({"severity_score": 101}, "severity_score"),
        ({"severity_score": -1}, "severity_score"),
        ({"latitude": 91.0}, "latitude"),
        ({"longitude": -181.0}, "longitude"),
        ({"ward_number": 46}, "ward_number"),
        ({"ward_number": 0}, "ward_number"),
        ({"ward_code": "   "}, "ward_code"),
        ({"reported_at": datetime(2026, 12, 5, 10, 30)}, "timezone-aware"),
        ({"description": "   "}, "description"),
    ],
)
def test_facts_that_cannot_have_come_from_a_complaint_are_rejected(
    overrides: dict[str, Any], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        sample_facts(**overrides)


def test_severity_text_is_the_score_the_table_stores() -> None:
    assert sample_facts(severity=Severity.CRITICAL, score=95).severity_text == "95/100"


def test_department_comes_from_the_category() -> None:
    assert sample_facts(ComplaintCategory.GARBAGE).department.code == "health_sanitation"
    assert sample_facts(ComplaintCategory.DRAINAGE).department.code == "drainage"


def test_facts_are_immutable() -> None:
    facts: ComplaintFacts = sample_facts()
    with pytest.raises(AttributeError):
        facts.severity_score = 99  # type: ignore[misc]
