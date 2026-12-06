"""Formal Kannada and English complaint letters.

The package turns a resolved complaint into the document that actually reaches a
corporation department, and keeps the numbers in it honest:

* :mod:`app.complaint_text.facts` - the frozen values a letter states, and the one
  place that decides how a coordinate, date and map link are written;
* :mod:`app.complaint_text.glossary` - one Kannada word per concept, each carrying
  its review status;
* :mod:`app.complaint_text.routing` - which department a category is addressed to;
* :mod:`app.complaint_text.templates` - the bilingual letter skeleton plus the
  category-specific sentence;
* :mod:`app.complaint_text.polish` - the optional, feature-flagged LLM rewrite;
* :mod:`app.complaint_text.validator` - proof that a rewrite kept every fact;
* :mod:`app.complaint_text.render` - the entry point that ties them together and
  falls back to the template whenever the rewrite cannot be trusted.

Typical use::

    facts = ComplaintFacts(
        complaint_id=complaint.id,
        category=complaint.category,
        ...
        department=department_contact_for_category(session, complaint.category),
    )
    letter = render_letter(facts, polisher_from_settings(settings))
    letter.subject.en, letter.subject.kn, letter.body.en, letter.body.kn
"""

from __future__ import annotations

from app.complaint_text.facts import BilingualText, ComplaintFacts
from app.complaint_text.glossary import (
    Term,
    category_label,
    severity_label,
    unreviewed_terms,
)
from app.complaint_text.polish import LlmTextPolisher, TextPolisher, polisher_from_settings
from app.complaint_text.render import ComplaintLetter, render_letter
from app.complaint_text.routing import (
    DEFAULT_CONTACTS,
    DepartmentContact,
    UnroutedCategory,
    department_contact_for_category,
)
from app.complaint_text.templates import CategoryTemplate, build_body, build_subject, template_for
from app.complaint_text.validator import FactsTamperedError, missing_facts, verify_facts

__all__ = [
    "DEFAULT_CONTACTS",
    "BilingualText",
    "CategoryTemplate",
    "ComplaintFacts",
    "ComplaintLetter",
    "DepartmentContact",
    "FactsTamperedError",
    "LlmTextPolisher",
    "Term",
    "TextPolisher",
    "UnroutedCategory",
    "build_body",
    "build_subject",
    "category_label",
    "department_contact_for_category",
    "missing_facts",
    "polisher_from_settings",
    "render_letter",
    "severity_label",
    "template_for",
    "unreviewed_terms",
    "verify_facts",
]
