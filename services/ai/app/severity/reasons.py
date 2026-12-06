"""Bilingual wording for the one-line severity reason.

The mobile app shows this sentence to the citizen, so it exists in English and in
Kannada, exactly like every other user-facing string in the project. The service
returns the reason *codes* as well: the API stores them for retraining and the
admin dashboard can group complaints by reason without parsing prose.

Every Kannada sentence here is a draft until a native speaker at Davanagere City
Corporation signs it off - see ``TODO(kn-review)`` at the bottom of the module.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

#: One short sentence per reason code, in both languages. Sentences are kept
#: number-free on purpose: they are joined with "; " in English and ", " in
#: Kannada, and a number inside a fragment reads badly in either language. The
#: measured values travel in the ``cues`` and ``components`` fields instead.
PHRASES: Mapping[str, Mapping[str, str]] = {
    "large_defect": {
        "en": "the affected area is large",
        "kn": "ಸಮಸ್ಯೆಯ ವಿಸ್ತಾರ ದೊಡ್ಡದಾಗಿದೆ",
    },
    "deep_defect": {
        "en": "the damage looks deep",
        "kn": "ಹಾನಿ ಆಳವಾಗಿದೆ",
    },
    "heavy_pile": {
        "en": "a large pile of waste has collected",
        "kn": "ತ್ಯಾಜ್ಯದ ರಾಶಿ ದೊಡ್ಡದಾಗಿದೆ",
    },
    "overflowing_drain": {
        "en": "the drain is overflowing",
        "kn": "ಚರಂಡಿ ಉಕ್ಕಿ ಹರಿಯುತ್ತಿದೆ",
    },
    "standing_water": {
        "en": "water is standing on the road",
        "kn": "ರಸ್ತೆಯಲ್ಲಿ ನೀರು ನಿಂತಿದೆ",
    },
    "near_school": {
        "en": "a school is close by",
        "kn": "ಶಾಲೆ ಸಮೀಪದಲ್ಲಿದೆ",
    },
    "near_hospital": {
        "en": "a hospital is close by",
        "kn": "ಆಸ್ಪತ್ರೆ ಸಮೀಪದಲ್ಲಿದೆ",
    },
    "near_market": {
        "en": "a market is close by",
        "kn": "ಸಂತೆ ಸಮೀಪದಲ್ಲಿದೆ",
    },
    "many_duplicates": {
        "en": "several citizens reported the same problem",
        "kn": "ಅನೇಕ ನಾಗರಿಕರು ಇದೇ ಸಮಸ್ಯೆಯನ್ನು ವರದಿ ಮಾಡಿದ್ದಾರೆ",
    },
    "long_open": {
        "en": "it has been open for several days",
        "kn": "ಕೆಲವು ದಿನಗಳಿಂದ ಬಗೆಹರಿದಿಲ್ಲ",
    },
    "arterial_road": {
        "en": "it is on a main road",
        "kn": "ಇದು ಮುಖ್ಯ ರಸ್ತೆಯಲ್ಲಿದೆ",
    },
    "collector_road": {
        "en": "it is on a busy road",
        "kn": "ಇದು ಜನಸಂದಣಿಯ ರಸ್ತೆಯಲ್ಲಿದೆ",
    },
    "immediate_danger": {
        "en": "it needs immediate attention",
        "kn": "ತಕ್ಷಣದ ಗಮನ ಅಗತ್ಯವಿದೆ",
    },
    "category_mismatch": {
        "en": "the photo does not match the chosen category",
        "kn": "ಫೋಟೋ ಮತ್ತು ಆಯ್ಕೆ ಮಾಡಿದ ವರ್ಗ ಹೊಂದಿಕೆಯಾಗುತ್ತಿಲ್ಲ",
    },
    "low_confidence": {
        "en": "the photo is not clear enough to be certain",
        "kn": "ಫೋಟೋ ಸಾಕಷ್ಟು ಸ್ಪಷ್ಟವಾಗಿಲ್ಲ",
    },
    "photo_uninformative": {
        "en": "the photo does not show a recognisable problem",
        "kn": "ಫೋಟೋದಲ್ಲಿ ಸಮಸ್ಯೆ ಸ್ಪಷ್ಟವಾಗಿ ಕಾಣುತ್ತಿಲ್ಲ",
    },
    "manual_review_required": {
        "en": "an officer must check this report",
        "kn": "ಅಧಿಕಾರಿಯೊಬ್ಬರು ಈ ದೂರನ್ನು ಪರಿಶೀಲಿಸಬೇಕು",
    },
}

#: Separator per language. English sentences are lower-case fragments, so the
#: first one is capitalised by :func:`render_reason`.
_SEPARATOR = {"en": "; ", "kn": ", "}


def render_reason(codes: Iterable[str], locale: str = "en") -> str:
    """Join reason codes into one readable sentence.

    Args:
        codes: Reason codes, most important first. Unknown codes are skipped
            rather than echoed: a caller must never see a raw identifier.
        locale: ``"en"`` or ``"kn"``.

    Returns:
        str: One sentence, ending with a full stop. Empty when no code is known.
    """
    if locale not in _SEPARATOR:
        raise ValueError(f"unsupported locale: {locale!r}")

    phrases: list[str] = []
    for code in codes:
        text = PHRASES.get(code, {}).get(locale)
        if text and text not in phrases:
            phrases.append(text)
    if not phrases:
        return ""
    sentence = _SEPARATOR[locale].join(phrases)
    return sentence[0].upper() + sentence[1:] + "."


# TODO(kn-review): every "kn" sentence above is a draft. A native Kannada speaker
# at Davanagere City Corporation must confirm the wording (especially "ಸಂತೆ" for
# market and "ಉಕ್ಕಿ ಹರಿಯುತ್ತಿದೆ" for an overflowing drain) before the app shows it.
