"""Bilingual notification text, and the one place language is chosen.

Every citizen-facing notification is written here, in English and in Kannada
script, and is stored already localized: the row a citizen reads never changes
because a template was edited later.

Language rules:

* a citizen's ``users.locale`` decides the language (``kn`` gets Kannada);
* anything else - ``None``, an empty string, an unsupported tag, a future ``fr`` -
  falls back to English rather than failing or sending an empty message;
* a missing translation for a known locale also falls back to English, so adding
  a language cannot produce a blank notification.

Kannada here is drafted, not reviewed: every line carries ``TODO(kn-review)`` until
a native speaker at the Corporation signs it off.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models.enums import NotificationKind

#: Languages the platform writes in, in fallback order.
SUPPORTED_LOCALES: tuple[str, ...] = ("en", "kn")

#: Language used when a preference is missing or unsupported.
DEFAULT_LOCALE = "en"


@dataclass(frozen=True, slots=True)
class NotificationMessage:
    """One notification, already in one language.

    Attributes:
        kind: Milestone that produced it.
        locale: Language of ``title`` and ``body``; always supported.
        title: Short title.
        body: Body text, including the after-photo link for a resolution.
    """

    kind: NotificationKind
    locale: str
    title: str
    body: str


def resolve_locale(preferred: str | None) -> str:
    """Return a supported language for a stored or requested preference.

    Args:
        preferred: A locale tag such as ``kn``, ``kn-IN``, ``en``, ``EN`` or
            ``None``.

    Returns:
        str: ``kn`` when the tag starts with Kannada's primary subtag, ``en`` for
        English or anything unrecognised.
    """
    normalized = (preferred or "").strip().lower().replace("_", "-")
    if not normalized:
        return DEFAULT_LOCALE
    primary = normalized.split("-", 1)[0]
    return primary if primary in SUPPORTED_LOCALES else DEFAULT_LOCALE


# TODO(kn-review): the title and body of every kind below, pending Corporation
# sign-off. The placeholders are filled from the complaint row, never from PII.
_TEMPLATES: dict[NotificationKind, dict[str, dict[str, tuple[str, str]]]] = {
    NotificationKind.RECEIVED: {
        "default": {
            "en": (
                "Complaint received",
                "We received complaint #{complaint_id}. It is being checked and will "
                "reach the right department shortly.",
            ),
            "kn": (
                "ದೂರು ಸ್ವೀಕರಿಸಲಾಗಿದೆ",
                "ನಿಮ್ಮ ದೂರು #{complaint_id} ಸ್ವೀಕರಿಸಲಾಗಿದೆ. ಅದನ್ನು ಪರಿಶೀಲಿಸಿ ಶೀಘ್ರದಲ್ಲೇ ಸೂಕ್ತ ಇಲಾಖೆಗೆ ರವಾನಿಸಲಾಗುತ್ತದೆ.",
            ),
        }
    },
    NotificationKind.FORWARDED: {
        "default": {
            "en": (
                "Complaint forwarded",
                "Complaint #{complaint_id} has been sent to the department responsible. "
                "You can follow its progress in the app.",
            ),
            "kn": (
                "ದೂರು ರವಾನೆಯಾಗಿದೆ",
                "ನಿಮ್ಮ ದೂರು #{complaint_id} ಜವಾಬ್ದಾರಿ ಇರುವ ಇಲಾಖೆಗೆ ರವಾನೆಯಾಗಿದೆ. "
                "ಅದರ ಪ್ರಗತಿಯನ್ನು ಅಪ್ಲಿಕೇಶನ್‌ನಲ್ಲಿ ನೋಡಬಹುದು.",
            ),
        }
    },
    NotificationKind.IN_PROGRESS: {
        "default": {
            "en": ("Work has started", "Work on complaint #{complaint_id} has started."),
            "kn": (
                "ಕೆಲಸ ಆರಂಭವಾಗಿದೆ",
                "ನಿಮ್ಮ ದೂರು #{complaint_id} ರ ಮೇಲೆ ಕೆಲಸ ಆರಂಭವಾಗಿದೆ.",
            ),
        }
    },
    NotificationKind.RESOLVED: {
        "default": {
            "en": (
                "Complaint resolved",
                "Complaint #{complaint_id} is marked resolved.",
            ),
            "kn": (
                "ದೂರು ಪರಿಹರಿಸಲಾಗಿದೆ",
                "ನಿಮ್ಮ ದೂರು #{complaint_id} ಪರಿಹರಿಸಲಾಗಿದೆ ಎಂದು ದಾಖಲಿಸಲಾಗಿದೆ.",
            ),
        }
    },
    NotificationKind.REOPENED: {
        "default": {
            "en": (
                "Complaint reopened",
                "Complaint #{complaint_id} was reopened and its resolution clock restarted.",
            ),
            "kn": (
                "ದೂರು ಮತ್ತೆ ತೆರೆಯಲಾಗಿದೆ",
                "ನಿಮ್ಮ ದೂರು #{complaint_id} ಮತ್ತೆ ತೆರೆಯಲಾಗಿದೆ ಮತ್ತು ಪರಿಹಾರದ ಗಡುವು ಮತ್ತೆ ಆರಂಭವಾಗಿದೆ.",
            ),
        }
    },
    NotificationKind.DUPLICATE_MERGED: {
        # The citizen whose report was merged into an existing complaint.
        "merged": {
            "en": (
                "Report merged",
                "Your report was merged into complaint #{merged_into} because it "
                "describes the same problem. Follow that complaint for updates.",
            ),
            "kn": (
                "ವರದಿ ಸೇರಿಸಲಾಗಿದೆ",
                "ನಿಮ್ಮ ವರದಿ ಅದೇ ಸಮಸ್ಯೆಯನ್ನು ವಿವರಿಸುವುದರಿಂದ ದೂರು #{merged_into} ಗೆ "
                "ಸೇರಿಸಲಾಗಿದೆ. ಮುಂದಿನ ಮಾಹಿತಿಗಾಗಿ ಆ ದೂರನ್ನು ಅನುಸರಿಸಿ.",
            ),
        },
        # The owner of the original, whose report now stands for more citizens.
        "default": {
            "en": (
                "More reports merged",
                "Another citizen reported the same problem, so complaint #{complaint_id} "
                "now counts {affected_count} reports.",
            ),
            "kn": (
                "ಹೆಚ್ಚಿನ ವರದಿಗಳು ಸೇರಿವೆ",
                "ಇನ್ನೊಬ್ಬ ನಾಗರಿಕರು ಅದೇ ಸಮಸ್ಯೆಯನ್ನು ವರದಿ ಮಾಡಿದ್ದಾರೆ; ಈಗ ದೂರು "
                "#{complaint_id} ಗೆ {affected_count} ವರದಿಗಳು ಸೇರಿವೆ.",
            ),
        },
    },
}

# TODO(kn-review): the after-photo line, pending Corporation sign-off.
_PHOTO_LINE: dict[str, str] = {
    "en": " After photo: {url}",
    "kn": " ಕೆಲಸದ ನಂತರದ ಫೋಟೋ: {url}",
}


def render_notification(
    kind: NotificationKind,
    locale: str | None,
    *,
    complaint_id: int,
    affected_count: int = 1,
    merged_into: int | None = None,
    after_photo_url: str | None = None,
) -> NotificationMessage:
    """Build the localized message for one milestone.

    Args:
        kind: Milestone being announced.
        locale: Requested language; unsupported values fall back to English.
        complaint_id: Complaint the message is about.
        affected_count: How many reports the complaint now stands for.
        merged_into: For ``duplicate_merged``, the original complaint id when this
            message addresses the citizen whose report was merged.
        after_photo_url: A shareable link to the after photo, used only for
            ``resolved``.

    Returns:
        NotificationMessage: Title and body in one supported language.
    """
    language = resolve_locale(locale)
    variants = _TEMPLATES[kind]
    variant = "merged" if merged_into is not None else "default"
    templates = variants[variant]
    # A language with no translation for this variant reads in English instead of
    # arriving blank.
    if language not in templates:
        language = DEFAULT_LOCALE
    title, body = templates[language]
    body = body.format(
        complaint_id=complaint_id,
        affected_count=affected_count,
        merged_into=merged_into if merged_into is not None else complaint_id,
    )
    if kind is NotificationKind.RESOLVED and after_photo_url:
        body += _PHOTO_LINE[language].format(url=after_photo_url)
    return NotificationMessage(kind=kind, locale=language, title=title, body=body)
