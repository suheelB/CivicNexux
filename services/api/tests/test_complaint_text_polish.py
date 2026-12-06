"""The optional polish pass: accepted only when it keeps every fact."""

from __future__ import annotations

import logging
from typing import Any

import httpx
import pytest
from app.complaint_text.polish import (
    POLISH_SYSTEM_PROMPT,
    LlmTextPolisher,
    polisher_from_settings,
)
from app.complaint_text.render import render_letter
from app.core.config import Settings
from app.models.enums import ComplaintCategory, Severity

from tests.complaint_text_samples import sample_facts
from tests.fakes import RecordingTextPolisher

LETTER_CATEGORIES = (
    ComplaintCategory.POTHOLE,
    ComplaintCategory.GARBAGE,
    ComplaintCategory.DRAINAGE,
)


def test_without_a_polisher_the_template_is_sent_untouched() -> None:
    facts = sample_facts()
    letter = render_letter(facts)
    assert letter.polished_locales == frozenset()
    assert letter.fallback_reasons == ()
    assert letter.body == letter.template_body
    assert "14.46450" in letter.body.en
    assert "14.46450" in letter.body.kn


def test_a_faithful_rewrite_is_accepted_in_both_languages() -> None:
    facts = sample_facts()
    polisher = RecordingTextPolisher(rewrite=lambda prompt: f"Respected Sir,\n\n{prompt}\n\nYours.")
    letter = render_letter(facts, polisher)

    assert letter.polished_locales == frozenset({"en", "kn"})
    assert letter.fallback_reasons == ()
    assert letter.body.en.startswith("Respected Sir,")
    assert letter.body.en != letter.template_body.en
    assert letter.template_body.en != letter.body.en
    assert letter.is_polished("kn") is True
    # The model was asked to rephrase the template, with the system rules attached.
    assert [system for system, _ in polisher.calls] == [POLISH_SYSTEM_PROMPT] * 2


def test_a_rewrite_that_moves_a_coordinate_is_rejected_for_that_language_only() -> None:
    facts = sample_facts()

    def tamper(prompt: str) -> str:
        if "Complaint No." in prompt:  # English body
            return prompt.replace("14.46450", "14.46460")
        return f"ಗೌರವಾನ್ವಿತರೇ,\n\n{prompt}"

    letter = render_letter(facts, RecordingTextPolisher(rewrite=tamper))

    assert letter.body.en == letter.template_body.en
    assert letter.body.kn != letter.template_body.kn
    assert letter.polished_locales == frozenset({"kn"})
    assert "14.46460" not in letter.body.en
    assert any("latitude" in reason for reason in letter.fallback_reasons)
    assert letter.is_polished("en") is False
    assert letter.is_polished("kn") is True


def test_a_polisher_that_answers_nothing_falls_back() -> None:
    letter = render_letter(sample_facts(), RecordingTextPolisher(rewrite=lambda _: None))
    assert letter.body == letter.template_body
    assert letter.polished_locales == frozenset()
    assert letter.fallback_reasons == ("en: polish unavailable", "kn: polish unavailable")


def test_a_polisher_that_raises_falls_back_and_names_the_error() -> None:
    def explode(_: str) -> str:
        raise RuntimeError("model exploded")

    letter = render_letter(sample_facts(), RecordingTextPolisher(rewrite=explode))
    assert letter.body == letter.template_body
    assert letter.fallback_reasons == (
        "en: polisher raised RuntimeError",
        "kn: polisher raised RuntimeError",
    )


def test_feature_flag_off_means_no_client_and_no_request() -> None:
    settings = Settings(
        llm_polish_enabled=False,
        llm_base_url="https://llm.example/v1",
        llm_api_key="secret",
    )
    assert polisher_from_settings(settings) is None


def test_flag_on_without_endpoint_or_key_still_uses_the_templates() -> None:
    assert polisher_from_settings(Settings(llm_polish_enabled=True, llm_base_url="")) is None
    assert (
        polisher_from_settings(
            Settings(llm_polish_enabled=True, llm_base_url="https://llm.example/v1")
        )
        is None
    )


def test_flag_on_with_a_complete_configuration_builds_the_client() -> None:
    settings = Settings(
        llm_polish_enabled=True,
        llm_base_url="https://llm.example/v1",
        llm_api_key="top-secret-key",
        llm_model="customer-model",
        llm_timeout_seconds=3.5,
    )
    polisher = polisher_from_settings(settings)
    assert isinstance(polisher, LlmTextPolisher)
    assert polisher.base_url == "https://llm.example/v1"
    assert polisher.model == "customer-model"
    assert polisher.timeout_seconds == 3.5


def test_client_posts_an_openai_chat_request(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        captured["url"] = url
        captured.update(kwargs)
        request = httpx.Request("POST", url)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "  polished letter  "}}]},
            request=request,
        )

    monkeypatch.setattr("app.complaint_text.polish.httpx.post", fake_post)
    polisher = LlmTextPolisher(
        base_url="https://llm.example/v1/", api_key="k", model="m", timeout_seconds=2.0
    )

    assert polisher.polish(system="rules", prompt="letter") == "polished letter"
    assert captured["url"] == "https://llm.example/v1/chat/completions"
    assert captured["headers"] == {"Authorization": "Bearer k"}
    assert captured["json"]["model"] == "m"
    assert captured["json"]["messages"][0] == {"role": "system", "content": "rules"}
    assert captured["json"]["messages"][1] == {"role": "user", "content": "letter"}
    assert captured["timeout"] == 2.0


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(500, text="boom", request=httpx.Request("POST", "https://llm.example")),
        httpx.Response(200, json={"choices": []}, request=httpx.Request("POST", "https://llm")),
        httpx.Response(
            200,
            json={"choices": [{"message": {"content": None}}]},
            request=httpx.Request("POST", "https://llm"),
        ),
        httpx.Response(
            200,
            json={"choices": [{"message": {"content": "   "}}]},
            request=httpx.Request("POST", "https://llm"),
        ),
    ],
)
def test_client_returns_none_instead_of_raising(
    response: httpx.Response, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.complaint_text.polish.httpx.post", lambda url, **_: response)
    polisher = LlmTextPolisher(base_url="https://llm.example/v1", api_key="k", model="m")
    assert polisher.polish(system="rules", prompt="letter") is None


def test_client_returns_none_when_the_network_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(url: str, **_: Any) -> httpx.Response:
        raise httpx.ConnectError("no route")

    monkeypatch.setattr("app.complaint_text.polish.httpx.post", fail)
    polisher = LlmTextPolisher(base_url="https://llm.example/v1", api_key="k", model="m")
    assert polisher.polish(system="rules", prompt="letter") is None


def test_a_failure_never_logs_the_key_or_the_letter(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def fail(url: str, **_: Any) -> httpx.Response:
        raise httpx.ConnectError("no route")

    monkeypatch.setattr("app.complaint_text.polish.httpx.post", fail)
    polisher = LlmTextPolisher(
        base_url="https://llm.example/v1", api_key="top-secret-key", model="m"
    )
    with caplog.at_level(logging.WARNING):
        assert polisher.polish(system="rules", prompt="citizen's private words") is None

    assert "top-secret-key" not in caplog.text
    assert "citizen's private words" not in caplog.text
    assert "ConnectError" in caplog.text


def test_polish_works_for_every_supported_category() -> None:
    for category in LETTER_CATEGORIES:
        facts = sample_facts(category, Severity.HIGH, 77)
        letter = render_letter(facts, RecordingTextPolisher(rewrite=lambda prompt: prompt))
        assert letter.polished_locales == frozenset({"en", "kn"})
        assert letter.body == letter.template_body
