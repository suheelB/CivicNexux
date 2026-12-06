"""Push (FCM) and SMS providers.

Two protocols, mirroring :mod:`app.dispatch.channels`:

* :class:`PushProvider` - FCM. ``mock`` is the default everywhere except a real
  deployment; ``fcm`` posts to the legacy HTTP endpoint with an FCM server key.
* :class:`SmsProvider` - the fallback. ``console`` logs a masked number and counts
  as delivered; ``http`` POSTs ``{to, body}`` to a provider webhook.

A provider never raises: it answers :class:`DeliveryResult` so the caller can write
a ``notification_deliveries`` row and try the next channel. That keeps a dead push
token from losing the SMS fallback.

Neither provider is ever given a citizen's name: a push carries a title, a body and
the complaint id; an SMS carries the same sentence plus the masked recipient.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from typing import Protocol

import httpx

from app.auth.phones import mask_phone
from app.core.config import Settings
from app.models.enums import NotificationChannel

logger = logging.getLogger(__name__)


def mask_token(token: str) -> str:
    """Return a log-safe label for an FCM token.

    Args:
        token: Registration token.

    Returns:
        str: ``device:***abcd``; never the whole token.
    """
    tail = token[-4:] if len(token) > 4 else ""
    return f"device:***{tail}"


@dataclass(frozen=True, slots=True)
class PushMessage:
    """One push notification ready to send.

    Attributes:
        token: FCM registration token of the target install.
        title: Localized title.
        body: Localized body.
        data: Extra string fields the app can act on (complaint id, kind).
    """

    token: str
    title: str
    body: str
    data: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class SmsMessage:
    """One SMS ready to send.

    Attributes:
        to: E.164 number, decrypted only for this call.
        body: Localized sentence.
    """

    to: str
    body: str


@dataclass(frozen=True, slots=True)
class DeliveryResult:
    """Outcome of one provider call.

    Attributes:
        ok: Whether the provider accepted the message.
        provider_message_id: Provider identifier, when one was returned.
        error: Short failure description, when ``ok`` is false. Never PII.
    """

    ok: bool
    provider_message_id: str | None = None
    error: str | None = None


class PushProvider(Protocol):
    """A way of sending one :class:`PushMessage`."""

    name: NotificationChannel

    def send(self, message: PushMessage) -> DeliveryResult:
        """Deliver ``message`` and report the outcome."""
        ...


class SmsProvider(Protocol):
    """A way of sending one :class:`SmsMessage`."""

    name: NotificationChannel

    def send(self, message: SmsMessage) -> DeliveryResult:
        """Deliver ``message`` and report the outcome."""
        ...


def _message_id(prefix: str) -> str:
    """Return an identifier shaped like a provider's for a local provider.

    Args:
        prefix: Provider slug used in the identifier.

    Returns:
        str: ``<prefix>-<uuid4 hex>``.
    """
    return f"{prefix}-{uuid.uuid4().hex}"


class MockPushProvider:
    """Accept every push and log a masked token; the development default."""

    name = NotificationChannel.PUSH

    def __init__(self) -> None:
        """Start with no recorded messages."""
        self.sent: list[PushMessage] = []

    def send(self, message: PushMessage) -> DeliveryResult:
        """Record the message, log its title, and report success.

        Args:
            message: Push being "delivered".

        Returns:
            DeliveryResult: Always successful.
        """
        logger.info("push (mock) to %s: %s", mask_token(message.token), message.title)
        self.sent.append(message)
        return DeliveryResult(ok=True, provider_message_id=_message_id("mock-push"))


class FcmPushProvider:
    """Send through FCM's legacy HTTP endpoint using an FCM server key.

    The HTTP v1 API (``/v1/projects/.../messages:send``) needs an OAuth2 access
    token minted from a service account, which is a deployment concern; the legacy
    endpoint accepts the server key directly and is enough to put the interface in
    place. Swapping the endpoint and the ``Authorization`` header is the whole
    change when the Corporation issues a service account.
    """

    name = NotificationChannel.PUSH

    def __init__(self, settings: Settings) -> None:
        """Store the endpoint, server key and timeout.

        Args:
            settings: ``FCM_ENDPOINT``, ``FCM_SERVER_KEY`` and
                ``PUSH_TIMEOUT_SECONDS``.
        """
        self._settings = settings

    def send(self, message: PushMessage) -> DeliveryResult:
        """POST one notification to FCM.

        Args:
            message: Push to deliver.

        Returns:
            DeliveryResult: The FCM message id, or the failure reason.
        """
        settings = self._settings
        payload = {
            "to": message.token,
            "notification": {"title": message.title, "body": message.body},
            "data": dict(message.data),
        }
        headers = {
            "Authorization": f"key={settings.fcm_server_key}",
            "Content-Type": "application/json",
        }
        try:
            response = httpx.post(
                settings.fcm_endpoint,
                json=payload,
                headers=headers,
                timeout=settings.push_timeout_seconds,
            )
            response.raise_for_status()
        except (httpx.HTTPError, OSError) as exc:
            return DeliveryResult(ok=False, error=f"{type(exc).__name__}: {exc}"[:500])

        body = response.json() if response.content else {}
        # The legacy endpoint answers 200 even for a bad token; the failure count is
        # in the body, so a stale install must not be logged as delivered.
        failures = int(body.get("failure") or 0) if isinstance(body, dict) else 0
        if failures:
            detail = str(body.get("results") or "")[:200]
            return DeliveryResult(ok=False, error=f"fcm rejected the token: {detail}")
        provider_id = body.get("multicast_id") if isinstance(body, dict) else None
        return DeliveryResult(
            ok=True, provider_message_id=str(provider_id) if provider_id is not None else None
        )


class ConsoleSmsProvider:
    """Log an SMS instead of sending it; the development default."""

    name = NotificationChannel.SMS

    def send(self, message: SmsMessage) -> DeliveryResult:
        """Log the masked recipient, never the body or the number.

        Args:
            message: SMS being "delivered".

        Returns:
            DeliveryResult: Always successful.
        """
        logger.info("sms (console) to %s: %d characters", mask_phone(message.to), len(message.body))
        return DeliveryResult(ok=True, provider_message_id=_message_id("console-sms"))


class HttpSmsProvider:
    """POST ``{to, body}`` to a contracted SMS gateway."""

    name = NotificationChannel.SMS

    def __init__(self, settings: Settings) -> None:
        """Store the endpoint, token and timeout.

        Args:
            settings: ``SMS_API_URL``, ``SMS_API_TOKEN`` and ``SMS_TIMEOUT_SECONDS``.
        """
        self._settings = settings

    def send(self, message: SmsMessage) -> DeliveryResult:
        """Send one SMS through the gateway.

        Args:
            message: SMS to deliver.

        Returns:
            DeliveryResult: The message id, or the failure reason.
        """
        settings = self._settings
        headers = {"Authorization": f"Bearer {settings.sms_api_token}"}
        try:
            response = httpx.post(
                settings.sms_api_url,
                json={"to": message.to, "body": message.body},
                headers=headers,
                timeout=settings.sms_timeout_seconds,
            )
            response.raise_for_status()
        except (httpx.HTTPError, OSError) as exc:
            return DeliveryResult(ok=False, error=f"{type(exc).__name__}: {exc}"[:500])
        body = response.json() if response.content else {}
        provider_id = body.get("id") if isinstance(body, dict) else None
        return DeliveryResult(
            ok=True, provider_message_id=str(provider_id) if provider_id is not None else None
        )


def push_provider_from_settings(settings: Settings) -> PushProvider:
    """Return the configured push provider.

    Args:
        settings: ``PUSH_PROVIDER`` and the FCM values.

    Returns:
        PushProvider: The mock provider or FCM.

    Raises:
        ValueError: ``PUSH_PROVIDER`` is unknown, or ``fcm`` without a server key.
    """
    provider = settings.push_provider.strip().lower()
    if provider == "mock":
        return MockPushProvider()
    if provider == "fcm":
        if not settings.fcm_server_key.strip():
            raise ValueError("PUSH_PROVIDER=fcm needs FCM_SERVER_KEY")
        return FcmPushProvider(settings)
    raise ValueError(f"unknown PUSH_PROVIDER {settings.push_provider!r}: use mock or fcm")


def sms_provider_from_settings(settings: Settings) -> SmsProvider:
    """Return the configured SMS fallback provider.

    Args:
        settings: ``SMS_PROVIDER`` and the gateway values.

    Returns:
        SmsProvider: The console provider or the HTTP gateway.

    Raises:
        ValueError: ``SMS_PROVIDER`` is unknown, or ``http`` without a URL.
    """
    provider = settings.sms_provider.strip().lower()
    if provider == "console":
        return ConsoleSmsProvider()
    if provider == "http":
        if not settings.sms_api_url.strip():
            raise ValueError("SMS_PROVIDER=http needs SMS_API_URL")
        return HttpSmsProvider(settings)
    raise ValueError(f"unknown SMS_PROVIDER {settings.sms_provider!r}: use console or http")
