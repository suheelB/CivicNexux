"""Formal letter templates: one per category, in English and in Kannada.

The three categories share one letter skeleton - addressee, subject, facts block,
request, signature - and differ only in the sentence that names the problem. Keeping
the skeleton in a single pair of builders means a new fact is added once instead of
six times, and the two languages cannot drift apart structurally.

Every Kannada string here is a draft. The Corporation's Kannada reviewer has not
approved it, which is why ``_subject_kn`` and ``_body_kn`` carry explicit
``TODO(kn-review)`` markers and ``CategoryTemplate.kn_reviewed`` stays ``False``;
``tests/test_complaint_text_kannada.py`` fails if either marker or flag is dropped.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.complaint_text.facts import ComplaintFacts
from app.complaint_text.glossary import category_label, severity_label
from app.complaint_text.routing import UnroutedCategory
from app.models.enums import ComplaintCategory


@dataclass(frozen=True, slots=True)
class CategoryTemplate:
    """The category-specific sentences a letter adds to the shared skeleton.

    Attributes:
        problem_en: English clause describing the problem, read after "complaint
            about".
        problem_kn: Kannada clause describing the same problem.
        kn_reviewed: ``True`` once a native speaker has approved ``problem_kn``.
    """

    problem_en: str
    problem_kn: str
    kn_reviewed: bool = False


CATEGORY_TEMPLATES: dict[ComplaintCategory, CategoryTemplate] = {
    ComplaintCategory.POTHOLE: CategoryTemplate(
        problem_en=(
            "a pothole on the road surface that is damaging vehicles and "
            "endangering two-wheeler riders"
        ),
        problem_kn=("ವಾಹನಗಳಿಗೆ ಹಾನಿಯಾಗುತ್ತಿರುವ ಮತ್ತು ದ್ವಿಚಕ್ರ ವಾಹನ ಸವಾರರಿಗೆ ಅಪಾಯವಾಗುತ್ತಿರುವ ರಸ್ತೆ ಗುಂಡಿ"),
    ),
    ComplaintCategory.GARBAGE: CategoryTemplate(
        problem_en=(
            "garbage that has not been cleared from a public spot, creating a "
            "health and sanitation hazard"
        ),
        problem_kn=("ಸಾರ್ವಜನಿಕ ಸ್ಥಳದಲ್ಲಿ ತೆಗೆಯದೆ ಉಳಿದಿರುವ, ಆರೋಗ್ಯ ಮತ್ತು ಸ್ವಚ್ಛತೆಗೆ ಅಪಾಯವನ್ನು ಉಂಟುಮಾಡುತ್ತಿರುವ ಕಸ"),
    ),
    ComplaintCategory.DRAINAGE: CategoryTemplate(
        problem_en=(
            "a blocked drain where water is stagnating and overflowing onto the "
            "street, making the area unsafe"
        ),
        problem_kn=(
            "ನೀರು ನಿಂತು ರಸ್ತೆಗೆ ಉಕ್ಕಿ ಹರಿಯುತ್ತಿರುವ, ಸುತ್ತಮುತ್ತಲಿನ ಪ್ರದೇಶವನ್ನು ಅಪಾಯಕಾರಿಯಾಗಿಸುತ್ತಿರುವ ಕಟ್ಟಿಕೊಂಡಿರುವ ಚರಂಡಿ"
        ),
    ),
}

# TODO(kn-review): all three ``problem_kn`` clauses above need a native speaker.


def template_for(category: ComplaintCategory) -> CategoryTemplate:
    """Return the template that describes ``category``.

    Args:
        category: Category the letter is for.

    Returns:
        CategoryTemplate: The category-specific sentences.

    Raises:
        UnroutedCategory: This release has no letter for that category.
    """
    template = CATEGORY_TEMPLATES.get(category)
    if template is None:
        raise UnroutedCategory(category)
    return template


def _subject_en(facts: ComplaintFacts) -> str:
    """Return the English subject line for ``facts``."""
    return (
        f"{category_label(facts.category, 'en')} complaint - "
        f"Complaint No. {facts.complaint_id} - "
        f"Ward {facts.ward_number} ({facts.ward_name_en}) - "
        f"Severity: {severity_label(facts.severity, 'en')} ({facts.severity_text})"
    )


def _subject_kn(facts: ComplaintFacts) -> str:  # TODO(kn-review): draft wording
    """Return the Kannada subject line for ``facts``."""
    return (
        f"{category_label(facts.category, 'kn')} ದೂರು - "
        f"ದೂರು ಸಂಖ್ಯೆ {facts.complaint_id} - "
        f"ವಾರ್ಡ್ {facts.ward_number} ({facts.ward_name_kn}) - "
        f"ತೀವ್ರತೆ: {severity_label(facts.severity, 'kn')} ({facts.severity_text})"
    )


def _body_en(facts: ComplaintFacts) -> str:
    """Return the full English letter body for ``facts``."""
    template = template_for(facts.category)
    return "\n".join(
        [
            "To",
            "The Commissioner",
            "Davanagere City Corporation",
            "Davanagere, Karnataka",
            "",
            f"Department: {facts.department.name_en}",
            f"Email: {facts.department.contact_email}",
            "",
            f"Subject: {_subject_en(facts)}",
            "",
            "Sir/Madam,",
            "",
            "I am filing a formal complaint about "
            f"{template.problem_en}, at the location given below, inside Davanagere "
            "city limits.",
            "",
            f"Complaint No.: {facts.complaint_id}",
            f"Category: {category_label(facts.category, 'en')}",
            f"Ward: {facts.ward_line('en')}",
            f"Coordinates: {facts.coordinates_text} (latitude, longitude, WGS84)",
            f"Location on map: {facts.maps_url}",
            f"Severity: {severity_label(facts.severity, 'en')} ({facts.severity_text})",
            f"Date of report: {facts.reported_on}",
            "",
            "Citizen's description:",
            facts.description_text("en"),
            "",
            "I request the Corporation to inspect this location and take the necessary "
            "action at the earliest.",
            "",
            "Yours faithfully,",
            "Citizen",
            "Civic Nexus, Davanagere",
        ]
    )


def _body_kn(facts: ComplaintFacts) -> str:  # TODO(kn-review): draft wording
    """Return the full Kannada letter body for ``facts``."""
    template = template_for(facts.category)
    return "\n".join(
        [
            "ಇದಕ್ಕೆ",
            "ಮಹಾಪೌರರು",
            "ದಾವಣಗೆರೆ ನಗರ ನಿಗಮ",
            "ದಾವಣಗೆರೆ, ಕರ್ನಾಟಕ",
            "",
            f"ಇಲಾಖೆ: {facts.department.name_kn}",
            f"ಇಮೇಲ್: {facts.department.contact_email}",
            "",
            f"ವಿಷಯ: {_subject_kn(facts)}",
            "",
            "ಗೌರವಾನ್ವಿತ ಮಹಾಪೌರರೇ,",
            "",
            "ದಾವಣಗೆರೆ ನಗರ ಮಿತಿಯೊಳಗಿನ, ಕೆಳಗೆ ನಮೂದಿಸಿದ ಸ್ಥಳದಲ್ಲಿ "
            f"{template.problem_kn} ಕುರಿತು ನಾನು ಅಧಿಕೃತ ದೂರನ್ನು ಸಲ್ಲಿಸುತ್ತಿದ್ದೇನೆ.",
            "",
            f"ದೂರು ಸಂಖ್ಯೆ: {facts.complaint_id}",
            f"ವರ್ಗ: {category_label(facts.category, 'kn')}",
            f"ವಾರ್ಡ್: {facts.ward_line('kn')}",
            f"ನಿರ್ದೇಶಾಂಕಗಳು: {facts.coordinates_text} (ಅಕ್ಷಾಂಶ, ರೇಖಾಂಶ, WGS84)",
            f"ನಕ್ಷೆಯಲ್ಲಿ ಸ್ಥಳ: {facts.maps_url}",
            f"ತೀವ್ರತೆ: {severity_label(facts.severity, 'kn')} ({facts.severity_text})",
            f"ದೂರು ದಾಖಲಿಸಿದ ದಿನಾಂಕ: {facts.reported_on}",
            "",
            "ನಾಗರಿಕರ ವಿವರಣೆ:",
            facts.description_text("kn"),
            "",
            "ಈ ಸ್ಥಳವನ್ನು ಪರಿಶೀಲಿಸಿ, ಅಗತ್ಯ ಕ್ರಮವನ್ನು ಶೀಘ್ರವಾಗಿ ಕೈಗೊಳ್ಳುವಂತೆ ಕೋರಿಕೊಳ್ಳುತ್ತೇನೆ.",
            "",
            "ಇಂತಿ ನಿಮ್ಮ ವಿಶ್ವಾಸಿ,",
            "ನಾಗರಿಕ",
            "ಸಿವಿಕ್ ನೆಕ್ಸಸ್, ದಾವಣಗೆರೆ",
        ]
    )


def build_subject(facts: ComplaintFacts, locale: str) -> str:
    """Return the subject line for ``facts`` in ``locale``.

    Args:
        facts: The complaint being written up.
        locale: ``en`` or ``kn``.

    Returns:
        str: The subject line.

    Raises:
        UnroutedCategory: This release has no letter for the complaint's category.
    """
    template_for(facts.category)
    return _subject_kn(facts) if locale.lower().startswith("kn") else _subject_en(facts)


def build_body(facts: ComplaintFacts, locale: str) -> str:
    """Return the complete letter body for ``facts`` in ``locale``.

    Args:
        facts: The complaint being written up.
        locale: ``en`` or ``kn``.

    Returns:
        str: The letter, ready to email or attach to a dispatch record.

    Raises:
        UnroutedCategory: This release has no letter for the complaint's category.
    """
    template_for(facts.category)
    return _body_kn(facts) if locale.lower().startswith("kn") else _body_en(facts)
