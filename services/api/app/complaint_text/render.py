"""Compose the bilingual complaint letter and vet the optional LLM rewrite.

:func:`render_letter` always produces a usable letter: the deterministic template is
built first, and a polished candidate only replaces a language's body when
:func:`app.complaint_text.validator.verify_facts` confirms every fact survived. Any
failure - model unreachable, malformed response, a changed coordinate - keeps the
template for that language and records why, so an officer can see the letter is the
authoritative one without reading the model's output.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.complaint_text.facts import BilingualText, ComplaintFacts
from app.complaint_text.polish import POLISH_SYSTEM_PROMPT, TextPolisher
from app.complaint_text.templates import build_body, build_subject
from app.complaint_text.validator import FactsTamperedError, verify_facts

logger = logging.getLogger(__name__)

LOCALES = ("en", "kn")


@dataclass(frozen=True, slots=True)
class ComplaintLetter:
    """A formal complaint in both languages, ready to email or attach to a dispatch.

    Attributes:
        subject: Subject line in English and Kannada.
        body: The letter to send. For a language the model rewrote and passed
            validation this is the polished text; otherwise it is the template.
        template_body: The deterministic body, always present, so a caller can
            resend it, diff it, or ignore the polished text entirely.
        polished_locales: The languages whose body came from the LLM.
        fallback_reasons: One entry per language that kept its template, for the log
            and for the dispatch record.
    """

    subject: BilingualText
    body: BilingualText
    template_body: BilingualText
    polished_locales: frozenset[str]
    fallback_reasons: tuple[str, ...]

    def is_polished(self, locale: str) -> bool:
        """Return whether ``locale``'s body came from the LLM.

        Args:
            locale: ``en`` or ``kn``.

        Returns:
            bool: ``True`` when the polished text was accepted.
        """
        return ("kn" if locale.lower().startswith("kn") else "en") in self.polished_locales


def _polish_locale(
    polisher: TextPolisher, original: str, facts: ComplaintFacts, locale: str
) -> tuple[str | None, str | None]:
    """Try to polish one language's body.

    Args:
        polisher: The model client.
        original: The deterministically built body.
        facts: The facts the rewrite must preserve.
        locale: ``en`` or ``kn``, used only in the reason text.

    Returns:
        tuple[str | None, str | None]: The accepted text (``None`` on rejection) and
        the reason for a rejection (``None`` on acceptance).
    """
    try:
        candidate = polisher.polish(system=POLISH_SYSTEM_PROMPT, prompt=original)
    except Exception as exc:  # noqa: BLE001 - a broken polisher must not lose the letter
        return None, f"{locale}: polisher raised {type(exc).__name__}"
    if candidate is None:
        return None, f"{locale}: polish unavailable"
    try:
        verify_facts(candidate, facts, locale)
    except FactsTamperedError as exc:
        return None, f"{locale}: {exc}"
    return candidate, None


def render_letter(facts: ComplaintFacts, polisher: TextPolisher | None = None) -> ComplaintLetter:
    """Build the formal letter for ``facts``, polished when a polisher is supplied.

    Args:
        facts: Complaint values already resolved (including any severity override).
        polisher: Optional LLM client. ``None`` - the default, and what
            :func:`app.complaint_text.polish.polisher_from_settings` returns while the
            feature flag is off - sends the templates untouched.

    Returns:
        ComplaintLetter: Both languages, plus the template body and the reasons any
        polished candidate was rejected.

    Raises:
        app.complaint_text.routing.UnroutedCategory: This release has no letter for
            the complaint's category.
    """
    subject = BilingualText(
        en=build_subject(facts, "en"),
        kn=build_subject(facts, "kn"),
    )
    template = BilingualText(
        en=build_body(facts, "en"),
        kn=build_body(facts, "kn"),
    )
    if polisher is None:
        return ComplaintLetter(
            subject=subject,
            body=template,
            template_body=template,
            polished_locales=frozenset(),
            fallback_reasons=(),
        )

    accepted: dict[str, str] = {}
    polished_locales: set[str] = set()
    reasons: list[str] = []
    for locale in LOCALES:
        text, reason = _polish_locale(polisher, template.for_locale(locale), facts, locale)
        if text is None:
            accepted[locale] = template.for_locale(locale)
            reasons.append(reason or f"{locale}: polish unavailable")
        else:
            accepted[locale] = text
            polished_locales.add(locale)

    if reasons:
        logger.info(
            "complaint %s kept the template for: %s",
            facts.complaint_id,
            "; ".join(reasons),
        )

    return ComplaintLetter(
        subject=subject,
        body=BilingualText(en=accepted["en"], kn=accepted["kn"]),
        template_body=template,
        polished_locales=frozenset(polished_locales),
        fallback_reasons=tuple(reasons),
    )
