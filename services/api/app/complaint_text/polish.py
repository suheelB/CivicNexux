"""The optional LLM pass that may only rephrase a complaint letter.

The model has exactly one job: make the deterministic letter read like a corporation
letter. It may not add, remove, translate, reorder or renumber facts - the receiving
office has to match the letter to the database row without trusting the model. The
guidance in :data:`POLISH_SYSTEM_PROMPT` is a request, not a guarantee, so
:func:`app.complaint_text.render.render_letter` verifies every result with
:func:`app.complaint_text.validator.verify_facts` and falls back to the template.

Nothing here runs unless ``COMPLAINT_TEXT_POLISH_ENABLED`` is true and both the
endpoint and the key are configured, so an unconfigured deployment makes no network
request at all. The API key is read from the environment and never logged; the letter
text is never logged either, because it contains the citizen's own description.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)

POLISH_PATH = "/chat/completions"

POLISH_SYSTEM_PROMPT = (
    "You rewrite a formal civic complaint letter submitted to Davanagere City "
    "Corporation, India. Keep the language of the input: English stays English and "
    "Kannada stays in Kannada script. You may only improve wording and grammar. You "
    "must not change, remove, add, translate or reorder any number, complaint id, "
    "ward number, coordinate, date, URL, severity label or severity score. Return the "
    "complete rewritten letter and nothing else, with no commentary."
)


class TextPolisher(Protocol):
    """A source of polished complaint text.

    Implementations return ``None`` rather than raising when the model is
    unreachable or misconfigured, because a letter must still go out.
    """

    def polish(self, *, system: str, prompt: str) -> str | None:
        """Return a rephrased version of ``prompt``, or ``None``.

        Args:
            system: Instructions describing what may and may not change.
            prompt: The deterministic letter to rephrase.

        Returns:
            str | None: The rewritten letter, or ``None`` when unavailable.
        """
        ...


@dataclass(frozen=True, slots=True)
class LlmTextPolisher:
    """A ``TextPolisher`` backed by an OpenAI-compatible chat completions endpoint.

    Attributes:
        base_url: Service root, for example ``https://api.example.com/v1``.
        api_key: Bearer token; never logged, never returned.
        model: Model name the endpoint expects.
        timeout_seconds: Hard limit for one rewrite attempt.
    """

    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = 8.0

    def polish(self, *, system: str, prompt: str) -> str | None:
        """Ask the model to rewrite ``prompt`` without changing its facts.

        Args:
            system: Instructions describing what may and may not change.
            prompt: The deterministic letter to rephrase.

        Returns:
            str | None: The rewritten letter, or ``None`` when the request failed or
            produced nothing usable.
        """
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }
        try:
            response = httpx.post(
                f"{self.base_url.rstrip('/')}{POLISH_PATH}",
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            body: Any = response.json()
            content = body["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            # Only the exception type: the message may echo the request body.
            logger.warning(
                "complaint text polish unavailable (%s); using the template", type(exc).__name__
            )
            return None

        if not isinstance(content, str):
            logger.warning("complaint text polish returned no text; using the template")
            return None
        return content.strip() or None


def polisher_from_settings(settings: Settings) -> TextPolisher | None:
    """Return the configured polisher, or ``None`` when the feature is off.

    Args:
        settings: Runtime configuration.

    Returns:
        TextPolisher | None: A ready client, or ``None`` when polishing is disabled
        or the endpoint or key is missing.
    """
    if not settings.llm_polish_enabled:
        return None
    if not settings.llm_base_url or not settings.llm_api_key:
        logger.warning(
            "complaint text polish is enabled but the endpoint or key is missing; "
            "using the templates"
        )
        return None
    return LlmTextPolisher(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
    )
