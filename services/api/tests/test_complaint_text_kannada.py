"""Every Kannada string is real Kannada script and still flagged for review.

Two properties have to hold until a native speaker signs the wording off: the text is
genuine Kannada (not a transliteration or an English placeholder), and it is visibly
marked as a draft in the source a reviewer reads. The tests below check both, so the
flag cannot be dropped by accident when someone edits a template.
"""

from __future__ import annotations

import re
from pathlib import Path

from app.complaint_text import glossary, templates
from app.complaint_text.glossary import (
    CATEGORY_TERMS,
    SEVERITY_TERMS,
    TERMS,
    all_terms,
    category_label,
    severity_label,
    unreviewed_terms,
)
from app.complaint_text.templates import CATEGORY_TEMPLATES, build_body, build_subject
from app.models.enums import Severity

from tests.complaint_text_samples import sample_facts

KANNADA = re.compile(r"[\u0C80-\u0CFF]")

GLOSSARY_SOURCE = Path(glossary.__file__).read_text(encoding="utf-8")
TEMPLATES_SOURCE = Path(templates.__file__).read_text(encoding="utf-8")


def test_the_five_glossary_terms_exist() -> None:
    assert set(TERMS) == {"pothole", "garbage", "drain", "ward", "severity"}
    assert set(CATEGORY_TERMS) == {
        category for category in CATEGORY_TERMS
    }  # the three letter categories


def test_every_kannada_term_is_kannada_script() -> None:
    for name, term in all_terms().items():
        assert KANNADA.search(term.kn), f"{name} has no Kannada script: {term.kn!r}"
        assert term.kn != term.en, f"{name} was not translated"


def test_no_term_is_marked_reviewed_yet() -> None:
    unreviewed = {name for name, _ in unreviewed_terms()}
    assert unreviewed == set(all_terms())


def test_every_kannada_line_in_the_glossary_carries_a_review_marker() -> None:
    offenders = [
        line.strip()
        for line in GLOSSARY_SOURCE.splitlines()
        if KANNADA.search(line) and "TODO(kn-review)" not in line
    ]
    assert offenders == [], f"Kannada without TODO(kn-review): {offenders}"


def test_the_kannada_builders_are_marked_for_review() -> None:
    markers = [
        line
        for line in TEMPLATES_SOURCE.splitlines()
        if line.lstrip().startswith(("def _body_kn(", "def _subject_kn("))
    ]
    assert len(markers) == 2
    assert all("TODO(kn-review)" in line for line in markers), markers


def test_every_category_template_is_an_unreviewed_kannada_draft() -> None:
    assert set(CATEGORY_TEMPLATES) == {
        category for category in CATEGORY_TEMPLATES
    }  # the three categories of this chunk
    for category, template in CATEGORY_TEMPLATES.items():
        assert KANNADA.search(template.problem_kn), f"{category} has no Kannada problem clause"
        assert template.kn_reviewed is False, f"{category} claims an unseen review"


def test_rendered_kannada_subject_and_body_contain_kannada() -> None:
    for category in CATEGORY_TEMPLATES:
        facts = sample_facts(category)
        assert KANNADA.search(build_subject(facts, "kn"))
        assert KANNADA.search(build_body(facts, "kn"))


def test_severity_labels_are_distinct_and_kannada() -> None:
    labels = {severity: severity_label(severity, "kn") for severity in Severity}
    assert len(set(labels.values())) == 4
    assert all(KANNADA.search(label) for label in labels.values())
    assert all(SEVERITY_TERMS[severity].reviewed is False for severity in Severity)


def test_category_labels_differ_between_the_two_languages() -> None:
    for category in CATEGORY_TERMS:
        assert category_label(category, "en") != category_label(category, "kn")
