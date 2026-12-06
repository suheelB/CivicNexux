"""Citizen notifications: FCM push, SMS fallback, and the stored history."""

from __future__ import annotations

from app.notifications.channels import (
    ConsoleSmsProvider,
    DeliveryResult,
    FcmPushProvider,
    HttpSmsProvider,
    MockPushProvider,
    PushMessage,
    PushProvider,
    SmsMessage,
    SmsProvider,
    mask_token,
    push_provider_from_settings,
    sms_provider_from_settings,
)
from app.notifications.messages import (
    DEFAULT_LOCALE,
    SUPPORTED_LOCALES,
    NotificationMessage,
    render_notification,
    resolve_locale,
)
from app.notifications.service import (
    STATUS_NOTIFICATIONS,
    NotificationOutcome,
    list_for_user,
    locale_for,
    notify_complaint,
    notify_status_change,
    register_device_token,
)

__all__ = [
    "DEFAULT_LOCALE",
    "STATUS_NOTIFICATIONS",
    "SUPPORTED_LOCALES",
    "ConsoleSmsProvider",
    "DeliveryResult",
    "FcmPushProvider",
    "HttpSmsProvider",
    "MockPushProvider",
    "NotificationMessage",
    "NotificationOutcome",
    "PushMessage",
    "PushProvider",
    "SmsMessage",
    "SmsProvider",
    "list_for_user",
    "locale_for",
    "mask_token",
    "notify_complaint",
    "notify_status_change",
    "push_provider_from_settings",
    "register_device_token",
    "render_notification",
    "resolve_locale",
    "sms_provider_from_settings",
]
