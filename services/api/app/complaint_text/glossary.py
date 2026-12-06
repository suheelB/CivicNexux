"""Kannada glossary for complaint text.

One Kannada word per concept, used by every letter, subject line and column heading
that names the concept, so wording cannot drift between the three categories or
between English and Kannada.

Review status is data, not a comment: each :class:`Term` carries ``reviewed=False``
until a native Kannada speaker at Davanagere City Corporation signs the wording
off, and :func:`unreviewed_terms` reports exactly what is left. Every Kannada
literal here also carries an explicit ``TODO(kn-review)`` marker on its own line so
a reviewer can find it in a diff; ``tests/test_complaint_text_kannada.py`` enforces
both the marker and the flag.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models.enums import ComplaintCategory, Severity

SUPPORTED_LOCALES = ("en", "kn")


@dataclass(frozen=True, slots=True)
class Term:
    """One concept with its English and Kannada wording.

    Attributes:
        en: English wording, capitalised the way a subject line wants it.
        kn: Kannada wording in Kannada script (never a transliteration).
        note: Short gloss for reviewers, describing the sense of the Kannada word.
        reviewed: ``True`` once a native speaker has approved ``kn``.
    """

    en: str
    kn: str
    note: str = ""
    reviewed: bool = False


# --- The five terms the glossary exists for --------------------------------
POTHOLE = Term(
    en="Pothole",
    kn="ರಸ್ತೆ ಗುಂಡಿ",  # TODO(kn-review): native speaker must confirm
    note="A hole worn into the road surface.",
)
GARBAGE = Term(
    en="Garbage",
    kn="ಕಸ",  # TODO(kn-review): native speaker must confirm
    note="Household and market waste left in the open.",
)
DRAIN = Term(
    en="Drainage",
    kn="ಚರಂಡಿ",  # TODO(kn-review): native speaker must confirm
    note="An open storm-water drain, as opposed to the underground sewer.",
)
WARD = Term(
    en="Ward",
    kn="ವಾರ್ಡ್",  # TODO(kn-review): native speaker must confirm the official spelling
    note="Corporation ward; the Corporation itself uses the loan word.",
)
SEVERITY = Term(
    en="Severity",
    kn="ತೀವ್ರತೆ",  # TODO(kn-review): native speaker must confirm
    note="How urgent the problem is, as a labelled 0-100 score.",
)

TERMS: dict[str, Term] = {
    "pothole": POTHOLE,
    "garbage": GARBAGE,
    "drain": DRAIN,
    "ward": WARD,
    "severity": SEVERITY,
}

# --- Severity bucket labels ------------------------------------------------
LOW = Term(
    en="Low",
    kn="ಕಡಿಮೆ",  # TODO(kn-review): native speaker must confirm
    note="Severity bucket for scores 0-24.",
)
MEDIUM = Term(
    en="Medium",
    kn="ಮಧ್ಯಮ",  # TODO(kn-review): native speaker must confirm
    note="Severity bucket for scores 25-49.",
)
HIGH = Term(
    en="High",
    kn="ಹೆಚ್ಚು",  # TODO(kn-review): native speaker must confirm
    note="Severity bucket for scores 50-79.",
)
CRITICAL = Term(
    en="Critical",
    kn="ಅತಿ ತೀವ್ರ",  # TODO(kn-review): native speaker must confirm
    note="Severity bucket for scores 80-100.",
)

SEVERITY_TERMS: dict[Severity, Term] = {
    Severity.LOW: LOW,
    Severity.MEDIUM: MEDIUM,
    Severity.HIGH: HIGH,
    Severity.CRITICAL: CRITICAL,
}

CATEGORY_TERMS: dict[ComplaintCategory, Term] = {
    ComplaintCategory.POTHOLE: POTHOLE,
    ComplaintCategory.GARBAGE: GARBAGE,
    ComplaintCategory.DRAINAGE: DRAIN,
}


def _pick(text: Term, locale: str) -> str:
    """Return the Kannada wording for ``kn`` and the English one otherwise.

    Args:
        text: The term to read.
        locale: BCP-47 tag or a plain ``en``/``kn`` code.

    Returns:
        str: The wording for that locale.
    """
    return text.kn if locale.lower().startswith("kn") else text.en


def category_label(category: ComplaintCategory, locale: str) -> str:
    """Return the display name of ``category`` in ``locale``.

    Args:
        category: Category to name.
        locale: ``en`` or ``kn``.

    Returns:
        str: The wording registered for this category in the requested language.

    Raises:
        KeyError: The category has no glossary entry in this release.
    """
    return _pick(CATEGORY_TERMS[category], locale)


def severity_label(severity: Severity, locale: str) -> str:
    """Return the display label of ``severity`` in ``locale``.

    Args:
        severity: Severity bucket to name.
        locale: ``en`` or ``kn``.

    Returns:
        str: The wording registered for this severity in the requested language.
    """
    return _pick(SEVERITY_TERMS[severity], locale)


def all_terms() -> dict[str, Term]:
    """Return every glossary entry keyed by a stable name.

    Returns:
        dict[str, Term]: The five concepts plus the four severity labels.
    """
    merged: dict[str, Term] = dict(TERMS)
    merged.update({f"severity_{severity.value}": term for severity, term in SEVERITY_TERMS.items()})
    return merged


def unreviewed_terms() -> tuple[tuple[str, Term], ...]:
    """Return every glossary entry a native speaker has not signed off yet.

    Returns:
        tuple[tuple[str, Term], ...]: ``(name, term)`` pairs, sorted by name.
    """
    return tuple(
        sorted(
            ((name, term) for name, term in all_terms().items() if not term.reviewed),
            key=lambda item: item[0],
        )
    )
