"""The validator: a rewritten letter keeps every fact or is rejected."""

from __future__ import annotations

import pytest
from app.complaint_text.render import render_letter
from app.complaint_text.templates import build_body, build_subject
from app.complaint_text.validator import FactsTamperedError, missing_facts, verify_facts
from app.models.enums import ComplaintCategory, Severity

from tests.complaint_text_samples import sample_facts

CATEGORIES = [ComplaintCategory.POTHOLE, ComplaintCategory.GARBAGE, ComplaintCategory.DRAINAGE]
SEVERITY_CASES = [(Severity.LOW, 12), (Severity.MEDIUM, 44), (Severity.HIGH, 71)]
LOCALES = ["en", "kn"]


@pytest.mark.parametrize("locale", LOCALES)
@pytest.mark.parametrize(("severity", "score"), SEVERITY_CASES)
@pytest.mark.parametrize("category", CATEGORIES)
def test_the_template_always_passes_its_own_facts(
    category: ComplaintCategory, severity: Severity, score: int, locale: str
) -> None:
    facts = sample_facts(category, severity, score)
    verify_facts(build_body(facts, locale), facts, locale)


def test_rendered_letter_passes_in_both_languages() -> None:
    facts = sample_facts()
    letter = render_letter(facts)
    verify_facts(letter.body.en, facts, "en")
    verify_facts(letter.body.kn, facts, "kn")
    assert "1234" in build_subject(facts, "en")


@pytest.mark.parametrize(
    ("original", "tampered"),
    [
        ("14.46450", "14.46460"),
        ("14.46450", "14.4645"),
        ("14.46450", "4.46450"),
    ],
)
def test_tampered_latitude_is_caught(original: str, tampered: str) -> None:
    facts = sample_facts()
    body = build_body(facts, "en")
    assert original in body
    errors = missing_facts(body.replace(original, tampered), facts, "en")
    assert any("latitude" in failure for failure in errors), errors


def test_tampered_longitude_is_caught() -> None:
    facts = sample_facts()
    body = build_body(facts, "en").replace("75.92130", "75.99999")
    with pytest.raises(FactsTamperedError) as raised:
        verify_facts(body, facts, "en")
    labels = "; ".join(raised.value.missing)
    assert "longitude 75.92130" in labels
    assert "unexpected coordinate 75.99999" in labels


def test_dropped_complaint_id_is_caught() -> None:
    facts = sample_facts()
    body = build_body(facts, "en").replace("1234", "9999")
    with pytest.raises(FactsTamperedError) as raised:
        verify_facts(body, facts, "en")
    assert "complaint id 1234" in "; ".join(raised.value.missing)


def test_changed_severity_score_is_caught() -> None:
    facts = sample_facts(severity=Severity.HIGH, score=71)
    body = build_body(facts, "en").replace("71/100", "21/100")
    with pytest.raises(FactsTamperedError) as raised:
        verify_facts(body, facts, "en")
    assert "severity score 71/100" in "; ".join(raised.value.missing)


def test_removed_kannada_severity_label_is_caught() -> None:
    facts = sample_facts(severity=Severity.CRITICAL, score=96)
    body = build_body(facts, "kn").replace("ಅತಿ ತೀವ್ರ", "ತೀವ್ರ")
    errors = missing_facts(body, facts, "kn")
    assert any("severity label (kn)" in failure for failure in errors), errors


def test_the_label_checked_is_the_one_for_the_text_language() -> None:
    facts = sample_facts(severity=Severity.CRITICAL, score=96)
    english = build_body(facts, "en")
    # The English letter is complete on its own...
    assert missing_facts(english, facts, "en") == ()
    # ...and cannot satisfy a Kannada check, because it has no Kannada label.
    assert any("severity label (kn)" in failure for failure in missing_facts(english, facts, "kn"))


def test_changed_map_link_is_caught() -> None:
    facts = sample_facts()
    body = build_body(facts, "en").replace(facts.maps_url, "https://maps.example/nowhere")
    with pytest.raises(FactsTamperedError) as raised:
        verify_facts(body, facts, "en")
    assert "map link" in "; ".join(raised.value.missing)


def test_an_extra_coordinate_is_caught_even_when_the_real_one_survives() -> None:
    facts = sample_facts()
    body = build_body(facts, "en") + "\nNearest landmark: 12.34567, 76.54321"
    with pytest.raises(FactsTamperedError) as raised:
        verify_facts(body, facts, "en")
    labels = "; ".join(raised.value.missing)
    assert "unexpected coordinate 12.34567" in labels
    assert "unexpected coordinate 76.54321" in labels


def test_empty_text_is_caught() -> None:
    assert missing_facts("   \n ", sample_facts(), "en") == ("text is empty",)


def test_reordering_and_extra_prose_are_allowed() -> None:
    facts = sample_facts()
    body = build_body(facts, "en")
    reworded = "Respected Sir, please treat this as urgent.\n\n" + body.replace("Sir/Madam,", "")
    verify_facts(reworded, facts, "en")


def test_error_names_the_language_it_checked() -> None:
    facts = sample_facts()
    with pytest.raises(FactsTamperedError) as raised:
        verify_facts("nothing useful here", facts, "kn")
    assert raised.value.locale == "kn"
    assert "(kn)" in str(raised.value)


def test_error_lists_every_failure_in_a_stable_order() -> None:
    facts = sample_facts()
    broken = build_body(facts, "en").replace("14.46450", "14.00000").replace("1234", "5678")
    first = missing_facts(broken, facts, "en")
    assert first == missing_facts(broken, facts, "en")
    assert first == (
        "complaint id 1234",
        "latitude 14.46450",
        "map link",
        "unexpected coordinate 14.00000",
    )
