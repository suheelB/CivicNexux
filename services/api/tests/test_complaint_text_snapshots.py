"""Snapshot tests: three categories, four severities, two languages.

Each snapshot is a whole letter - subject line, blank line, body - so a change to
wording, spacing, the facts block or the order of lines shows up as a reviewable
diff instead of passing silently. Regenerate deliberately with::

    UPDATE_SNAPSHOTS=1 pytest tests/test_complaint_text_snapshots.py

then read the diff before committing it.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from app.complaint_text.render import render_letter
from app.models.enums import ComplaintCategory, Severity

from tests.complaint_text_samples import sample_facts

SNAPSHOT_DIR = Path(__file__).resolve().parent / "snapshots" / "complaint_text"

CATEGORIES = [ComplaintCategory.POTHOLE, ComplaintCategory.GARBAGE, ComplaintCategory.DRAINAGE]
SEVERITY_CASES = [
    (Severity.LOW, 12),
    (Severity.MEDIUM, 44),
    (Severity.HIGH, 71),
    (Severity.CRITICAL, 96),
]
LOCALES = ["en", "kn"]


def assert_snapshot(name: str, text: str) -> None:
    """Compare ``text`` with its snapshot, rewriting it when asked to.

    Args:
        name: File stem, for example ``en_pothole_low``.
        text: The rendered letter.
    """
    path = SNAPSHOT_DIR / f"{name}.txt"
    if os.environ.get("UPDATE_SNAPSHOTS") == "1":
        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    assert path.exists(), f"missing snapshot {path.name}; run UPDATE_SNAPSHOTS=1 pytest"
    expected = path.read_text(encoding="utf-8")
    assert text == expected, (
        f"snapshot mismatch for {path.name}\n--- expected ---\n{expected}\n--- actual ---\n{text}"
    )


@pytest.mark.parametrize("locale", LOCALES)
@pytest.mark.parametrize(("severity", "score"), SEVERITY_CASES)
@pytest.mark.parametrize("category", CATEGORIES)
def test_letter_snapshot(
    category: ComplaintCategory, severity: Severity, score: int, locale: str
) -> None:
    facts = sample_facts(category, severity, score)
    letter = render_letter(facts)
    text = f"{letter.subject.for_locale(locale)}\n\n{letter.body.for_locale(locale)}"
    assert_snapshot(f"{locale}_{category.value}_{severity.value}", text)


def test_every_snapshot_exists() -> None:
    expected = {
        f"{locale}_{category.value}_{severity.value}.txt"
        for category in CATEGORIES
        for severity, _ in SEVERITY_CASES
        for locale in LOCALES
    }
    present = {path.name for path in SNAPSHOT_DIR.glob("*.txt")}
    assert expected <= present, f"missing: {sorted(expected - present)}"
