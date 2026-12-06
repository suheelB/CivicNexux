"""Proof that a rephrased letter still states every fact it was given.

The optional LLM pass is useful only if its output can be trusted with the things a
corporation department will act on. Rather than trusting the prompt, every fact is
re-derived from the original :class:`ComplaintFacts` and searched for in the
candidate text; a single missing or altered fact rejects the whole candidate and the
caller keeps the deterministic template.

Checks are per language, because the severity label is language-specific: an English
letter must say "High" and a Kannada letter must say "ಹೆಚ್ಚು". Everything else - the
id, coordinates, map link and score - is identical in both.

The coordinate rule is the strict half: the text may contain the complaint's two
coordinates and no other five-decimal number. That catches the realistic failure -
the model "tidying" 14.46450 into 14.4645 or 14.4646 - as well as any invented
coordinate, while leaving prose, punctuation and reordering free.
"""

from __future__ import annotations

import re

from app.complaint_text.facts import COORDINATE_DECIMALS, ComplaintFacts
from app.complaint_text.glossary import severity_label

_DECIMAL = re.compile(rf"\d+\.\d{{{COORDINATE_DECIMALS}}}")


class FactsTamperedError(ValueError):
    """Raised when a candidate letter lost or changed a fact.

    Attributes:
        locale: Language the text was checked as.
        missing: Human-readable labels for every check that failed, in a stable
            order, so a log line says exactly what the model did.
    """

    def __init__(self, missing: tuple[str, ...], *, locale: str) -> None:
        """Build the error from the failed checks.

        Args:
            missing: Labels of the facts that did not survive.
            locale: Language the text was checked as.
        """
        self.missing = missing
        self.locale = locale
        super().__init__(f"candidate text changed or dropped ({locale}): " + "; ".join(missing))


def _contains_number(text: str, value: int) -> bool:
    """Return whether ``text`` contains ``value`` as a standalone number.

    Args:
        text: Text to search.
        value: Integer to look for.

    Returns:
        bool: ``True`` when the digits appear and are not part of a longer number.
    """
    return re.search(rf"(?<!\d){value}(?!\d)", text) is not None


def missing_facts(text: str, facts: ComplaintFacts, locale: str) -> tuple[str, ...]:
    """Return every fact that ``text`` failed to preserve.

    Args:
        text: Candidate letter, in the language named by ``locale``.
        facts: The facts the letter must state.
        locale: ``en`` or ``kn``; selects which severity label must appear.

    Returns:
        tuple[str, ...]: Empty when the text is faithful; otherwise one label per
        failed check.
    """
    if not text.strip():
        return ("text is empty",)

    failures: list[str] = []
    if not _contains_number(text, facts.complaint_id):
        failures.append(f"complaint id {facts.complaint_id}")
    if facts.latitude_text not in text:
        failures.append(f"latitude {facts.latitude_text}")
    if facts.longitude_text not in text:
        failures.append(f"longitude {facts.longitude_text}")
    if facts.maps_url not in text:
        failures.append("map link")

    if facts.severity_text not in text:
        failures.append(f"severity score {facts.severity_text}")
    label = severity_label(facts.severity, locale)
    if label.lower() not in text.lower():
        failures.append(f"severity label ({locale}) {label!r}")

    expected = {facts.latitude_text, facts.longitude_text}
    unexpected = sorted(set(_DECIMAL.findall(text)) - expected)
    failures.extend(f"unexpected coordinate {value}" for value in unexpected)

    return tuple(failures)


def verify_facts(text: str, facts: ComplaintFacts, locale: str) -> None:
    """Confirm that ``text`` states every fact of ``facts`` unchanged.

    Args:
        text: Candidate letter body produced by the template or the LLM.
        facts: The facts the letter must state.
        locale: ``en`` or ``kn``; the language the candidate is written in.

    Returns:
        None: The text is faithful.

    Raises:
        FactsTamperedError: The text dropped, altered or invented a fact.
    """
    failures = missing_facts(text, facts, locale)
    if failures:
        raise FactsTamperedError(failures, locale=locale)
