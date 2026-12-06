"""Dispatch: routing a complaint and sending it to a department."""

from __future__ import annotations

from app.dispatch.channels import (
    Channel,
    ConsoleEmailChannel,
    HttpWhatsAppChannel,
    MockWhatsAppChannel,
    OutboundMessage,
    SendResult,
    SmtpEmailChannel,
    channels_from_settings,
    email_channel_from_settings,
    whatsapp_channel_from_settings,
)
from app.dispatch.delivery import Attempt, backoff_delay, deliver

__all__ = [
    "Attempt",
    "Channel",
    "ConsoleEmailChannel",
    "HttpWhatsAppChannel",
    "MockWhatsAppChannel",
    "OutboundMessage",
    "SendResult",
    "SmtpEmailChannel",
    "backoff_delay",
    "channels_from_settings",
    "deliver",
    "email_channel_from_settings",
    "whatsapp_channel_from_settings",
]
