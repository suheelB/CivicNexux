"""Email and WhatsApp delivery for complaints and SLA notices.

Two providers each, chosen by settings:

* email - ``console`` (development and tests: one log line, counted as delivered)
  or ``smtp`` (a real mailbox);
* WhatsApp - ``mock`` (no provider is contracted yet) or ``http`` (a JSON webhook).

A channel never raises: it returns :class:`SendResult` so the caller can write a
``dispatch_log`` row and decide on a retry. That keeps a broken SMTP server from
rolling back a complaint that is already in the database.
"""

from __future__ import annotations

import logging
import smtplib
import uuid
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

import httpx

from app.core.config import Settings
from app.models.enums import DispatchChannel

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class OutboundMessage:
    """One bilingual message ready for any channel.

    Attributes:
        recipient: Mailbox or E.164 number. Department contacts only, never a
            citizen's address or number.
        subject_en: Subject line in English.
        subject_kn: Subject line in Kannada.
        body_en: English body.
        body_kn: Kannada body, in Kannada script.
    """

    recipient: str
    subject_en: str
    subject_kn: str
    body_en: str
    body_kn: str

    @property
    def subject(self) -> str:
        """Return the subject with both languages, English first."""
        return f"{self.subject_en} | {self.subject_kn}"

    @property
    def body(self) -> str:
        """Return the body with both languages separated by a rule."""
        return f"{self.body_en}\n\n---\n\n{self.body_kn}"


@dataclass(frozen=True, slots=True)
class SendResult:
    """Outcome of one channel call.

    Attributes:
        ok: Whether the provider accepted the message.
        provider_message_id: Provider identifier, when one was returned.
        error: Short failure description, when ``ok`` is false. Never contains PII.
    """

    ok: bool
    provider_message_id: str | None = None
    error: str | None = None


class Channel(Protocol):
    """A way of sending one :class:`OutboundMessage`."""

    name: DispatchChannel

    def send(self, message: OutboundMessage) -> SendResult:
        """Deliver ``message`` and report the outcome."""
        ...


def _message_id(prefix: str) -> str:
    """Return a deterministic-shaped identifier for a local provider.

    Args:
        prefix: Provider slug used in the identifier.

    Returns:
        str: ``<prefix>-<uuid4 hex>``.
    """
    return f"{prefix}-{uuid.uuid4().hex}"


class ConsoleEmailChannel:
    """Log an email instead of sending it; the development and test default."""

    name = DispatchChannel.EMAIL

    def send(self, message: OutboundMessage) -> SendResult:
        """Log one line - recipient and subject, never the body - and succeed."""
        logger.info("email (console) to %s: %s", message.recipient, message.subject)
        return SendResult(ok=True, provider_message_id=_message_id("console-email"))


class SmtpEmailChannel:
    """Send through an SMTP relay configured by ``SMTP_*`` settings."""

    name = DispatchChannel.EMAIL

    def __init__(self, settings: Settings) -> None:
        """Store the connection settings; nothing is opened until ``send``.

        Args:
            settings: Host, port, credentials, sender and TLS flag.
        """
        self._settings = settings

    def send(self, message: OutboundMessage) -> SendResult:
        """Build a text email and hand it to the relay.

        Args:
            message: Bilingual message to send.

        Returns:
            SendResult: Success, or the failure reason for the dispatch log.
        """
        settings = self._settings
        email = EmailMessage()
        email["From"] = settings.smtp_from
        email["To"] = message.recipient
        email["Subject"] = message.subject
        email.set_content(message.body)
        try:
            with smtplib.SMTP(
                settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds
            ) as client:
                if settings.smtp_use_tls:
                    client.starttls()
                if settings.smtp_username:
                    client.login(settings.smtp_username, settings.smtp_password)
                client.send_message(email)
        except (OSError, smtplib.SMTPException) as exc:
            return SendResult(ok=False, error=f"{type(exc).__name__}: {exc}"[:500])
        return SendResult(ok=True, provider_message_id=_message_id("smtp"))


class MockWhatsAppChannel:
    """Accept every message and log it; stands in until a provider is contracted."""

    name = DispatchChannel.WHATSAPP

    def send(self, message: OutboundMessage) -> SendResult:
        """Log the recipient and subject, then report success.

        Args:
            message: Bilingual message to "send".

        Returns:
            SendResult: Always successful.
        """
        logger.info("whatsapp (mock) to %s: %s", message.recipient, message.subject)
        return SendResult(ok=True, provider_message_id=_message_id("mock-whatsapp"))


class HttpWhatsAppChannel:
    """POST the bilingual message as JSON to a provider webhook."""

    name = DispatchChannel.WHATSAPP

    def __init__(self, settings: Settings) -> None:
        """Store the endpoint, token and timeout.

        Args:
            settings: ``WHATSAPP_API_URL``, token and timeout.
        """
        self._settings = settings

    def send(self, message: OutboundMessage) -> SendResult:
        """POST ``{to, subject, body}`` to the webhook.

        Args:
            message: Bilingual message to send.

        Returns:
            SendResult: Success with the provider id, or the failure reason.
        """
        settings = self._settings
        payload = {
            "to": message.recipient,
            "subject": message.subject,
            "body": message.body,
        }
        headers = {"Authorization": f"Bearer {settings.whatsapp_api_token}"}
        try:
            response = httpx.post(
                settings.whatsapp_api_url,
                json=payload,
                headers=headers,
                timeout=settings.whatsapp_timeout_seconds,
            )
            response.raise_for_status()
        except (httpx.HTTPError, OSError) as exc:
            return SendResult(ok=False, error=f"{type(exc).__name__}: {exc}"[:500])
        provider_id = response.json().get("id") if response.content else None
        return SendResult(ok=True, provider_message_id=str(provider_id) if provider_id else None)


def email_channel_from_settings(settings: Settings) -> Channel:
    """Return the configured email channel.

    Args:
        settings: ``EMAIL_PROVIDER`` and the ``SMTP_*`` values.

    Returns:
        Channel: An SMTP channel when a host is configured, otherwise the console.

    Raises:
        ValueError: ``EMAIL_PROVIDER`` is neither ``console`` nor ``smtp``, or it is
            ``smtp`` with no host.
    """
    provider = settings.email_provider.strip().lower()
    if provider == "console":
        return ConsoleEmailChannel()
    if provider == "smtp":
        if not settings.smtp_host.strip():
            raise ValueError("EMAIL_PROVIDER=smtp needs SMTP_HOST")
        return SmtpEmailChannel(settings)
    raise ValueError(f"unknown EMAIL_PROVIDER {settings.email_provider!r}: use console or smtp")


def whatsapp_channel_from_settings(settings: Settings) -> Channel:
    """Return the configured WhatsApp channel.

    Args:
        settings: ``WHATSAPP_PROVIDER`` and the webhook values.

    Returns:
        Channel: The mock channel or the HTTP webhook.

    Raises:
        ValueError: ``WHATSAPP_PROVIDER`` is neither ``mock`` nor ``http``, or it is
            ``http`` with no URL.
    """
    provider = settings.whatsapp_provider.strip().lower()
    if provider == "mock":
        return MockWhatsAppChannel()
    if provider == "http":
        if not settings.whatsapp_api_url.strip():
            raise ValueError("WHATSAPP_PROVIDER=http needs WHATSAPP_API_URL")
        return HttpWhatsAppChannel(settings)
    raise ValueError(f"unknown WHATSAPP_PROVIDER {settings.whatsapp_provider!r}: use mock or http")


def channels_from_settings(settings: Settings) -> list[Channel]:
    """Return both configured channels, email first.

    Args:
        settings: Runtime configuration.

    Returns:
        list[Channel]: The email and WhatsApp channels.
    """
    return [email_channel_from_settings(settings), whatsapp_channel_from_settings(settings)]
