"""Shared sample facts for the complaint-text tests.

One complaint per category, with coordinates that sit inside the sample wards and
print without rounding surprises, so the snapshots and the validator tests describe
the same document.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.complaint_text.facts import IST, ComplaintFacts
from app.complaint_text.routing import DepartmentContact, default_contact
from app.models.enums import ComplaintCategory, Severity

DESCRIPTIONS: dict[ComplaintCategory, str] = {
    ComplaintCategory.POTHOLE: (
        "Two bikes fell here yesterday. The hole is about a foot deep and fills with "
        "water at night."
    ),
    ComplaintCategory.GARBAGE: (
        "The bin has not been emptied for four days. Stray dogs are pulling the waste "
        "onto the footpath."
    ),
    ComplaintCategory.DRAINAGE: (
        "Water has been standing for three days and now smells. Mosquitoes are breeding "
        "next to the school gate."
    ),
}


def department_for(category: ComplaintCategory) -> DepartmentContact:
    """Return the built-in department contact for ``category``."""
    return default_contact(category)


def sample_facts(
    category: ComplaintCategory = ComplaintCategory.POTHOLE,
    severity: Severity = Severity.MEDIUM,
    score: int = 40,
    **overrides: Any,
) -> ComplaintFacts:
    """Build one :class:`ComplaintFacts` with sensible defaults.

    Args:
        category: Category to write the letter for.
        severity: Severity bucket the officer or AI settled on.
        score: 0-100 score belonging to ``severity``.
        **overrides: Any field to replace, for the validation tests.

    Returns:
        ComplaintFacts: The sample complaint.
    """
    values: dict[str, Any] = {
        "complaint_id": 1234,
        "category": category,
        "severity": severity,
        "severity_score": score,
        "latitude": 14.4645,
        "longitude": 75.9213,
        "ward_number": 7,
        "ward_code": "W07",
        "ward_name_en": "Vinobha Nagar",
        "ward_name_kn": "ವಿನೋಬಾ ನಗರ",
        "department": default_contact(category),
        "reported_at": datetime(2026, 12, 5, 10, 30, tzinfo=IST),
        "description": DESCRIPTIONS[category],
    }
    values.update(overrides)
    return ComplaintFacts(**values)
