"""Write the notification history and deliver it.

The flow for one milestone (:func:`notify_complaint`):

1. read the citizen - a deleted account is never contacted again;
2. pick the language from ``users.locale`` and render the message;
3. store a ``notifications`` row before anything is sent, so the citizen's history
   is complete even if every provider is down;
4. try push to the newest active device token;
5. if that was impossible or failed, fall back to SMS to the number kept
   encrypted for exactly this purpose;
6. record every channel call in ``notification_deliveries`` and mark the row
   ``sent``, ``failed`` or ``skipped``.

A notification is never retried behind the citizen's back: a milestone is not a
legal document, and re-sending yesterday's "work has started" would confuse more
than help. Failures stay visible to staff in the delivery log.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.clock import utcnow
from app.auth.phones import PhoneCipher, mask_phone
from app.core.config import Settings
from app.models.complaint import Complaint
from app.models.device import DeviceToken
from app.models.enums import (
    ComplaintStatus,
    NotificationChannel,
    NotificationKind,
    NotificationStatus,
)
from app.models.notification import Notification, NotificationDelivery
from app.models.user import User
from app.notifications.channels import (
    DeliveryResult,
    PushMessage,
    PushProvider,
    SmsMessage,
    SmsProvider,
    mask_token,
    push_provider_from_settings,
    sms_provider_from_settings,
)
from app.notifications.messages import NotificationMessage, render_notification, resolve_locale

logger = logging.getLogger(__name__)

#: Statuses that notify the citizen, and what they say.
STATUS_NOTIFICATIONS: dict[ComplaintStatus, NotificationKind] = {
    ComplaintStatus.FORWARDED: NotificationKind.FORWARDED,
    ComplaintStatus.IN_PROGRESS: NotificationKind.IN_PROGRESS,
    ComplaintStatus.RESOLVED: NotificationKind.RESOLVED,
    ComplaintStatus.REOPENED: NotificationKind.REOPENED,
}


@dataclass(frozen=True, slots=True)
class NotificationOutcome:
    """What one notification achieved.

    Attributes:
        notification_id: Stored ``notifications`` row.
        kind: Milestone announced.
        locale: Language the message was written in.
        status: Sent, failed or skipped.
        channel: Channel that delivered it, or ``None``.
    """

    notification_id: int
    kind: NotificationKind
    locale: str
    status: NotificationStatus
    channel: NotificationChannel | None


def _newest_token(session: Session, user_id: int) -> str | None:
    """Return the newest active FCM token for an account.

    Args:
        session: Open session.
        user_id: Citizen's id.

    Returns:
        str | None: The token, or ``None`` when the app never registered one.
    """
    statement = (
        select(DeviceToken.token)
        .where(DeviceToken.user_id == user_id, DeviceToken.active.is_(True))
        .order_by(DeviceToken.last_seen_at.desc(), DeviceToken.id.desc())
        .limit(1)
    )
    return session.execute(statement).scalar_one_or_none()


def _phone(settings: Settings, citizen: User) -> str | None:
    """Return the citizen's number for the SMS fallback, when one is stored.

    Args:
        settings: Supplies ``PHONE_ENCRYPTION_KEY``.
        citizen: Citizen being notified.

    Returns:
        str | None: Decrypted E.164 number, or ``None`` when there is none or the
        ciphertext cannot be read (for example after a key rotation).
    """
    if not citizen.phone_encrypted:
        return None
    return PhoneCipher(settings.phone_encryption_key).decrypt(citizen.phone_encrypted)


def _record(
    session: Session,
    notification: Notification,
    *,
    channel: NotificationChannel,
    recipient: str,
    result: DeliveryResult,
    now: datetime,
) -> NotificationDelivery:
    """Append one delivery attempt and return the row.

    Args:
        session: Open session; the row is added and flushed.
        notification: Notification being delivered.
        channel: Push or SMS.
        recipient: Masked address.
        result: Provider outcome.
        now: Current UTC time.

    Returns:
        NotificationDelivery: The stored attempt.
    """
    attempts = session.execute(
        select(func.count())
        .select_from(NotificationDelivery)
        .where(
            NotificationDelivery.notification_id == notification.id,
            NotificationDelivery.channel == channel,
        )
    ).scalar_one()
    row = NotificationDelivery(
        notification_id=notification.id,
        channel=channel,
        attempt=int(attempts) + 1,
        status=NotificationStatus.SENT if result.ok else NotificationStatus.FAILED,
        recipient=recipient,
        provider_message_id=result.provider_message_id,
        error=None if result.ok else (result.error or "unknown send failure")[:1000],
        sent_at=now if result.ok else None,
    )
    session.add(row)
    session.flush()
    return row


def _mark_sent(
    notification: Notification,
    *,
    channel: NotificationChannel,
    provider_message_id: str | None,
    now: datetime,
) -> None:
    """Stamp a notification as delivered over one channel.

    Args:
        notification: Row being updated.
        channel: Channel that accepted it.
        provider_message_id: Identifier returned by the provider.
        now: Current UTC time.
    """
    notification.status = NotificationStatus.SENT
    notification.channel = channel
    notification.provider_message_id = provider_message_id
    notification.sent_at = now
    notification.error = None


def notify_complaint(
    session: Session,
    settings: Settings,
    complaint: Complaint,
    kind: NotificationKind,
    *,
    push: PushProvider | None = None,
    sms: SmsProvider | None = None,
    after_photo_url: str | None = None,
    merged_into: int | None = None,
    now: datetime | None = None,
) -> NotificationOutcome | None:
    """Notify the citizen who owns ``complaint`` and commit the result.

    Args:
        session: Open session; committed here.
        settings: Language-independent configuration: providers, phone key, the
            master switch.
        complaint: Complaint the milestone belongs to.
        kind: Milestone to announce.
        push: Push provider override; built from settings when omitted.
        sms: SMS fallback override; built from settings when omitted.
        after_photo_url: Shareable link to the after photo, for ``resolved``.
        merged_into: Original complaint id, when telling a citizen their report was
            merged into an existing one.
        now: Current UTC time, injected for tests.

    Returns:
        NotificationOutcome | None: The stored notification, or ``None`` when
        notifications are off, the account is gone or deleted, or the complaint has
        no citizen.
    """
    if not settings.notifications_enabled:
        return None

    citizen = session.get(User, complaint.user_id)
    if citizen is None or citizen.is_deleted:
        # DPDP erasure: an account that asked to be forgotten is not contacted again,
        # not even about complaints it still owns.
        return None

    timestamp = now or utcnow()
    message = render_notification(
        kind,
        citizen.locale,
        complaint_id=complaint.id,
        affected_count=complaint.affected_count,
        merged_into=merged_into,
        after_photo_url=after_photo_url,
    )
    notification = Notification(
        user_id=citizen.id,
        complaint_id=complaint.id,
        kind=kind,
        locale=message.locale,
        title=message.title,
        body=message.body,
        status=NotificationStatus.PENDING,
    )
    session.add(notification)
    session.flush()

    push_provider = push or push_provider_from_settings(settings)
    sms_provider = sms or sms_provider_from_settings(settings)
    errors: list[str] = []

    token = _newest_token(session, citizen.id)
    if token is None:
        # Nothing to address: not a delivery failure, so no log row is invented.
        errors.append("no_push_token")
    else:
        result = push_provider.send(
            PushMessage(
                token=token,
                title=message.title,
                body=message.body,
                data={"complaint_id": str(complaint.id), "kind": kind.value},
            )
        )
        _record(
            session,
            notification,
            channel=NotificationChannel.PUSH,
            recipient=mask_token(token),
            result=result,
            now=timestamp,
        )
        if result.ok:
            _mark_sent(
                notification,
                channel=NotificationChannel.PUSH,
                provider_message_id=result.provider_message_id,
                now=timestamp,
            )
        else:
            errors.append(f"push: {result.error or 'unknown'}")

    if notification.status is not NotificationStatus.SENT:
        phone = _phone(settings, citizen)
        if phone is None:
            errors.append("no_phone")
        else:
            sms_result = sms_provider.send(
                SmsMessage(to=phone, body=f"{message.title}: {message.body}")
            )
            _record(
                session,
                notification,
                channel=NotificationChannel.SMS,
                recipient=mask_phone(phone),
                result=sms_result,
                now=timestamp,
            )
            if sms_result.ok:
                _mark_sent(
                    notification,
                    channel=NotificationChannel.SMS,
                    provider_message_id=sms_result.provider_message_id,
                    now=timestamp,
                )
            else:
                errors.append(f"sms: {sms_result.error or 'unknown'}")

    if notification.status is not NotificationStatus.SENT:
        notification.status = NotificationStatus.SKIPPED if errors else NotificationStatus.FAILED
        notification.error = "; ".join(errors)[:1000]

    session.commit()
    logger.info(
        "notification %s for complaint %s (%s, %s): %s",
        notification.id,
        complaint.id,
        kind.value,
        notification.locale,
        notification.status.value,
    )
    return NotificationOutcome(
        notification_id=notification.id,
        kind=kind,
        locale=notification.locale,
        status=notification.status,
        channel=notification.channel,
    )


def notify_status_change(
    session: Session,
    settings: Settings,
    complaint: Complaint,
    target: ComplaintStatus,
    *,
    push: PushProvider | None = None,
    sms: SmsProvider | None = None,
    after_photo_url: str | None = None,
    now: datetime | None = None,
) -> NotificationOutcome | None:
    """Notify the citizen after a status change, when that status has a message.

    Args:
        session: Open session; committed by :func:`notify_complaint`.
        settings: Runtime configuration.
        complaint: Complaint that changed.
        target: Status it moved to.
        push: Push provider override, for tests.
        sms: SMS fallback override, for tests.
        after_photo_url: Shareable after-photo link, for ``resolved``.
        now: Current UTC time, injected for tests.

    Returns:
        NotificationOutcome | None: The notification, or ``None`` when this status
        is not one the citizen hears about.
    """
    kind = STATUS_NOTIFICATIONS.get(target)
    if kind is None:
        return None
    return notify_complaint(
        session,
        settings,
        complaint,
        kind,
        push=push,
        sms=sms,
        after_photo_url=after_photo_url,
        now=now,
    )


def list_for_user(
    session: Session, citizen: User, *, limit: int, offset: int
) -> list[Notification]:
    """Return one citizen's notifications, newest first.

    Args:
        session: Open session.
        citizen: Owner asking for their history.
        limit: Page size.
        offset: Rows to skip.

    Returns:
        list[Notification]: The citizen's own rows only.
    """
    statement = (
        select(Notification)
        .where(Notification.user_id == citizen.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(session.execute(statement).scalars())


def register_device_token(
    session: Session, citizen: User, *, token: str, platform: str, now: datetime | None = None
) -> DeviceToken:
    """Register or refresh an FCM token for an account.

    The token row follows the account that registered it last: the same handset can
    be signed into a different citizen tomorrow, and the previous owner must stop
    receiving that phone's notifications.

    Args:
        session: Open session; the caller commits.
        citizen: Account using the install.
        token: FCM registration token.
        platform: ``android``, ``ios`` or ``web``.
        now: Current UTC time, injected for tests.

    Returns:
        DeviceToken: The stored row.
    """
    timestamp = now or utcnow()
    existing = session.execute(
        select(DeviceToken).where(DeviceToken.token == token)
    ).scalar_one_or_none()
    if existing is None:
        existing = DeviceToken(
            user_id=citizen.id,
            token=token,
            platform=platform,
            last_seen_at=timestamp,
            active=True,
        )
        session.add(existing)
    else:
        existing.user_id = citizen.id
        existing.platform = platform
        existing.last_seen_at = timestamp
        existing.active = True
    session.flush()
    return existing


def locale_for(citizen: User) -> str:
    """Return the language a citizen's notifications are written in.

    Args:
        citizen: Account being notified.

    Returns:
        str: ``en`` or ``kn``.
    """
    return resolve_locale(citizen.locale)


__all__ = [
    "NotificationMessage",
    "NotificationOutcome",
    "STATUS_NOTIFICATIONS",
    "list_for_user",
    "locale_for",
    "notify_complaint",
    "notify_status_change",
    "register_device_token",
]
