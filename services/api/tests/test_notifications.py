"""Citizen notifications: language, fallback and delivery logging (chunk 7).

The acceptance points are the section headings: Kannada text for a Kannada
citizen, English for everyone else (including an unsupported tag), and a delivery
log that records the failed push and the SMS that rescued it. The remaining tests
cover the six triggers and the two endpoints.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta

import pytest
from app.auth.clock import utcnow
from app.auth.phones import PhoneCipher, mask_phone
from app.dispatch.channels import OutboundMessage, SendResult
from app.dispatch.service import dispatch_complaint
from app.models.device import DeviceToken
from app.models.enums import (
    ComplaintCategory,
    ComplaintStatus,
    DispatchChannel,
    NotificationChannel,
    NotificationKind,
    NotificationStatus,
    UserRole,
)
from app.models.notification import Notification, NotificationDelivery
from app.models.user import User
from app.notifications.channels import DeliveryResult, PushMessage, SmsMessage, mask_token
from app.notifications.messages import render_notification, resolve_locale
from app.notifications.service import (
    notify_complaint,
    notify_status_change,
    register_device_token,
)
from app.status.machine import transition_status
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tests.chunk6_helpers import LATITUDE, LONGITUDE, make_complaint
from tests.conftest import api_test_settings, bearer
from tests.fakes import RecordingMediaStorage
from tests.images import jpeg_bytes

PHONE = "+918192123456"
TOKEN = "fcm-token-abcdefghijklmnop"


def _kannada(text: str) -> bool:
    """Return whether ``text`` contains Kannada script characters."""
    return any(0x0C80 <= ord(character) <= 0x0CFF for character in text)


class RecordingPush:
    """A push provider that records messages and can fail."""

    name = NotificationChannel.PUSH

    def __init__(self, *, fail: bool = False) -> None:
        """Configure the fake.

        Args:
            fail: Whether every call fails, as a dead token would.
        """
        self.fail = fail
        self.sent: list[PushMessage] = []
        self.calls: list[PushMessage] = []

    def send(self, message: PushMessage) -> DeliveryResult:
        """Record the call and answer success or failure."""
        self.calls.append(message)
        if self.fail:
            return DeliveryResult(ok=False, error="fcm 401: invalid key")
        self.sent.append(message)
        return DeliveryResult(ok=True, provider_message_id="push-1")


class RecordingSms:
    """An SMS provider that records messages and can fail."""

    name = NotificationChannel.SMS

    def __init__(self, *, fail: bool = False) -> None:
        """Configure the fake.

        Args:
            fail: Whether every call fails.
        """
        self.fail = fail
        self.sent: list[SmsMessage] = []
        self.calls: list[SmsMessage] = []

    def send(self, message: SmsMessage) -> DeliveryResult:
        """Record the call and answer success or failure."""
        self.calls.append(message)
        if self.fail:
            return DeliveryResult(ok=False, error="gateway 502")
        self.sent.append(message)
        return DeliveryResult(ok=True, provider_message_id="sms-1")


class FakeDepartmentChannel:
    """The chunk-6 email channel, so a dispatch can be driven without SMTP."""

    name = DispatchChannel.EMAIL

    def __init__(self) -> None:
        """Start with no messages."""
        self.sent: list[OutboundMessage] = []

    def send(self, message: OutboundMessage) -> SendResult:
        """Accept the message and record it."""
        self.sent.append(message)
        return SendResult(ok=True, provider_message_id="mail-1")


def _citizen_with_phone(session: Session, citizen: User, *, locale: str = "en") -> User:
    """Give a citizen a locale and the encrypted phone notifications decrypt."""
    citizen.locale = locale
    citizen.phone_encrypted = PhoneCipher(api_test_settings().phone_encryption_key).encrypt(PHONE)
    session.flush()
    return citizen


def _stored(session: Session, notification_id: int) -> Notification:
    """Load one notification row."""
    row = session.get(Notification, notification_id)
    assert row is not None
    return row


def _deliveries(session: Session, notification_id: int) -> list[NotificationDelivery]:
    """Return the delivery attempts for a notification, oldest first."""
    return list(
        session.execute(
            select(NotificationDelivery)
            .where(NotificationDelivery.notification_id == notification_id)
            .order_by(NotificationDelivery.id)
        ).scalars()
    )


# --- localization ---------------------------------------------------------


def test_a_kannada_citizen_is_told_in_kannada(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, wards[1])
    _citizen_with_phone(db_session, citizen, locale="kn")
    register_device_token(db_session, citizen, token=TOKEN, platform="android")
    push = RecordingPush()

    outcome = notify_complaint(
        db_session,
        api_test_settings(),
        complaint,
        NotificationKind.RECEIVED,
        push=push,
        sms=RecordingSms(),
    )

    assert outcome is not None
    row = _stored(db_session, outcome.notification_id)
    assert row.locale == "kn"
    assert _kannada(row.title)
    assert _kannada(row.body)
    assert f"#{complaint.id}" in row.body
    # The push the citizen's phone receives is the same localized text.
    assert push.sent[0].title == row.title
    assert push.sent[0].body == row.body


def test_an_english_citizen_is_told_in_english(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, wards[1])
    _citizen_with_phone(db_session, citizen, locale="en")
    register_device_token(db_session, citizen, token=TOKEN, platform="android")

    outcome = notify_complaint(
        db_session,
        api_test_settings(),
        complaint,
        NotificationKind.IN_PROGRESS,
        push=RecordingPush(),
        sms=RecordingSms(),
    )

    assert outcome is not None
    row = _stored(db_session, outcome.notification_id)
    assert row.locale == "en"
    assert row.title == "Work has started"
    assert not _kannada(row.body)


@pytest.mark.parametrize(
    ("preference", "expected"),
    [
        ("kn", "kn"),
        ("kn-IN", "kn"),
        ("KN", "kn"),
        ("en-GB", "en"),
        ("en", "en"),
        ("fr", "en"),
        ("", "en"),
        (None, "en"),
    ],
)
def test_language_falls_back_to_english(preference: str | None, expected: str) -> None:
    assert resolve_locale(preference) == expected


def test_an_unsupported_language_renders_english_rather_than_blank() -> None:
    message = render_notification(
        NotificationKind.RESOLVED, "fr", complaint_id=42, after_photo_url="https://x/after.jpg"
    )

    assert message.locale == "en"
    assert "Complaint #42" in message.body
    assert not _kannada(message.body)


def test_a_missing_translation_falls_back_to_english(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    """A language with no strings for a variant still produces a real message."""
    complaint = make_complaint(db_session, citizen, wards[1])
    # Hindi is not a supported notification language; asking for it must not raise.
    message = render_notification(
        NotificationKind.DUPLICATE_MERGED, "hi", complaint_id=complaint.id, merged_into=7
    )

    assert message.locale == "en"
    assert "#7" in message.body


# --- delivery logging -----------------------------------------------------


def test_a_failed_push_falls_back_to_sms_and_logs_both_attempts(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, wards[1])
    _citizen_with_phone(db_session, citizen, locale="kn")
    register_device_token(db_session, citizen, token=TOKEN, platform="android")
    push = RecordingPush(fail=True)
    sms = RecordingSms()

    outcome = notify_complaint(
        db_session,
        api_test_settings(),
        complaint,
        NotificationKind.FORWARDED,
        push=push,
        sms=sms,
    )

    assert outcome is not None
    row = _stored(db_session, outcome.notification_id)
    assert row.status is NotificationStatus.SENT
    assert row.channel is NotificationChannel.SMS
    assert row.sent_at is not None
    assert f"#{complaint.id}" in sms.sent[0].body

    attempts = _deliveries(db_session, row.id)
    assert [(attempt.channel, attempt.status) for attempt in attempts] == [
        (NotificationChannel.PUSH, NotificationStatus.FAILED),
        (NotificationChannel.SMS, NotificationStatus.SENT),
    ]
    assert attempts[0].attempt == 1
    assert attempts[0].error == "fcm 401: invalid key"
    assert attempts[0].sent_at is None
    assert attempts[1].sent_at is not None

    # Recipients are masked in the log: neither a token nor a phone number is stored.
    assert attempts[0].recipient == mask_token(TOKEN)
    assert TOKEN not in (attempts[0].recipient or "")
    assert attempts[1].recipient == mask_phone(PHONE)
    assert PHONE not in (attempts[1].recipient or "")


def test_a_notification_is_still_stored_when_nothing_can_be_reached(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, wards[1])
    sms = RecordingSms()

    outcome = notify_complaint(
        db_session,
        api_test_settings(),
        complaint,
        NotificationKind.RESOLVED,
        push=RecordingPush(),
        sms=sms,
    )

    assert outcome is not None
    row = _stored(db_session, outcome.notification_id)
    assert row.status is NotificationStatus.SKIPPED
    assert row.channel is None
    assert "no_push_token" in (row.error or "")
    assert "no_phone" in (row.error or "")
    # Nothing was addressed, so no delivery row claims otherwise.
    assert _deliveries(db_session, row.id) == []
    assert sms.calls == []


def test_a_failed_push_with_no_phone_is_recorded_as_skipped(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, wards[1])
    register_device_token(db_session, citizen, token=TOKEN, platform="android")

    outcome = notify_complaint(
        db_session,
        api_test_settings(),
        complaint,
        NotificationKind.RECEIVED,
        push=RecordingPush(fail=True),
        sms=RecordingSms(fail=True),
    )

    assert outcome is not None
    row = _stored(db_session, outcome.notification_id)
    assert row.status is NotificationStatus.SKIPPED
    assert "push: fcm 401" in (row.error or "")


def test_a_deleted_citizen_is_not_notified(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, wards[1])
    citizen.deleted_at = utcnow()
    db_session.flush()

    outcome = notify_complaint(
        db_session,
        api_test_settings(),
        complaint,
        NotificationKind.RECEIVED,
        push=RecordingPush(),
        sms=RecordingSms(),
    )

    assert outcome is None
    assert db_session.execute(select(func.count()).select_from(Notification)).scalar_one() == 0


# --- the six triggers -----------------------------------------------------


def test_a_resolved_message_carries_the_after_photo_link(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(
        db_session,
        citizen,
        wards[1],
        status=ComplaintStatus.RESOLVED,
        after_photo_url="complaints/1/after/00.jpg",
    )
    _citizen_with_phone(db_session, citizen, locale="en")
    register_device_token(db_session, citizen, token=TOKEN, platform="android")

    outcome = notify_complaint(
        db_session,
        api_test_settings(),
        complaint,
        NotificationKind.RESOLVED,
        push=RecordingPush(),
        sms=RecordingSms(),
        after_photo_url="https://files.example/after.jpg",
    )

    assert outcome is not None
    assert "https://files.example/after.jpg" in _stored(db_session, outcome.notification_id).body


def test_both_sides_of_a_duplicate_merge_are_told(
    db_session: Session, citizen: User, citizen_factory: Callable[..., User], wards: dict[int, int]
) -> None:
    reporter = citizen_factory()
    original = make_complaint(db_session, citizen, wards[1])
    duplicate = make_complaint(db_session, reporter, wards[1], status=ComplaintStatus.DUPLICATE)
    original.affected_count = 3
    db_session.flush()

    owner_outcome = notify_complaint(
        db_session,
        api_test_settings(),
        original,
        NotificationKind.DUPLICATE_MERGED,
        push=RecordingPush(),
        sms=RecordingSms(),
    )
    reporter_outcome = notify_complaint(
        db_session,
        api_test_settings(),
        duplicate,
        NotificationKind.DUPLICATE_MERGED,
        push=RecordingPush(),
        sms=RecordingSms(),
        merged_into=original.id,
    )

    assert owner_outcome is not None and reporter_outcome is not None
    owner_body = _stored(db_session, owner_outcome.notification_id).body
    reporter_body = _stored(db_session, reporter_outcome.notification_id).body
    assert f"#{original.id}" in owner_body
    assert "3 reports" in owner_body
    assert f"#{original.id}" in reporter_body


def test_a_status_change_picks_the_matching_message(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, wards[1], status=ComplaintStatus.FORWARDED)
    _citizen_with_phone(db_session, citizen, locale="kn")
    register_device_token(db_session, citizen, token=TOKEN, platform="android")

    transition_status(db_session, complaint, ComplaintStatus.IN_PROGRESS)
    outcome = notify_status_change(
        db_session,
        api_test_settings(),
        complaint,
        complaint.status,
        push=RecordingPush(),
        sms=RecordingSms(),
    )

    assert outcome is not None
    row = _stored(db_session, outcome.notification_id)
    assert row.kind is NotificationKind.IN_PROGRESS
    assert row.locale == "kn"

    # A status with no citizen-facing message notifies nobody.
    assert (
        notify_status_change(db_session, api_test_settings(), complaint, ComplaintStatus.CLOSED)
        is None
    )


def test_dispatch_sends_the_forwarded_notification(
    db_session: Session, citizen: User, wards: dict[int, int]
) -> None:
    complaint = make_complaint(db_session, citizen, wards[1])
    _citizen_with_phone(db_session, citizen, locale="en")
    register_device_token(db_session, citizen, token=TOKEN, platform="android")

    outcome = dispatch_complaint(
        db_session, api_test_settings(), complaint, [FakeDepartmentChannel()]
    )

    assert outcome.dispatched is True
    rows = list(
        db_session.execute(
            select(Notification).where(Notification.complaint_id == complaint.id)
        ).scalars()
    )
    assert [row.kind for row in rows] == [NotificationKind.FORWARDED]
    assert rows[0].status is NotificationStatus.SENT


def test_posting_a_complaint_stores_the_received_notification(
    client: TestClient, citizen: User, wards: dict[int, int], db_session: Session
) -> None:
    response = client.post(
        "/complaints",
        data={"category": "pothole", "latitude": str(LATITUDE), "longitude": str(LONGITUDE)},
        files=[("photos", ("photo.jpg", jpeg_bytes(), "image/jpeg"))],
        headers=bearer(citizen),
    )

    assert response.status_code == 201
    complaint_id = response.json()["id"]
    rows = list(
        db_session.execute(
            select(Notification).where(Notification.complaint_id == complaint_id)
        ).scalars()
    )
    assert [row.kind for row in rows] == [NotificationKind.RECEIVED]
    assert f"#{complaint_id}" in rows[0].body


# --- endpoints ------------------------------------------------------------


def test_the_history_returns_only_the_callers_own_notifications(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
    db_session: Session,
) -> None:
    other = citizen_factory()
    mine = make_complaint(db_session, citizen, wards[1])
    theirs = make_complaint(db_session, other, wards[1], category=ComplaintCategory.GARBAGE)
    my_outcome = notify_complaint(
        db_session,
        api_test_settings(),
        mine,
        NotificationKind.RECEIVED,
        push=RecordingPush(),
        sms=RecordingSms(),
    )
    notify_complaint(
        db_session,
        api_test_settings(),
        theirs,
        NotificationKind.RECEIVED,
        push=RecordingPush(),
        sms=RecordingSms(),
    )
    assert my_outcome is not None

    response = client.get("/notifications", headers=bearer(citizen))

    assert response.status_code == 200
    body = response.json()
    assert [item["id"] for item in body] == [my_outcome.notification_id]
    assert body[0]["kind"] == NotificationKind.RECEIVED.value
    assert body[0]["complaint_id"] == mine.id


def test_registering_a_token_twice_moves_it_to_the_new_owner(
    client: TestClient, citizen: User, citizen_factory: Callable[..., User], db_session: Session
) -> None:
    other = citizen_factory()
    first = client.post("/notifications/devices", json={"token": TOKEN}, headers=bearer(citizen))
    second = client.post(
        "/notifications/devices",
        json={"token": TOKEN, "platform": "ios"},
        headers=bearer(other),
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["platform"] == "ios"

    rows = list(db_session.execute(select(DeviceToken)).scalars())
    assert len(rows) == 1
    assert rows[0].user_id == other.id
    assert rows[0].active is True


def test_staff_status_change_notifies_the_citizen(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
    db_session: Session,
) -> None:
    staff = citizen_factory(UserRole.WARD_ENGINEER)
    complaint = make_complaint(db_session, citizen, wards[1], status=ComplaintStatus.FORWARDED)
    _citizen_with_phone(db_session, citizen, locale="kn")
    register_device_token(db_session, citizen, token=TOKEN, platform="android")

    response = client.post(
        f"/admin/complaints/{complaint.id}/status",
        json={"status": "in_progress", "note": "crew on site"},
        headers=bearer(staff),
    )

    assert response.status_code == 200
    assert response.json() == {
        "complaint_id": complaint.id,
        "status": ComplaintStatus.IN_PROGRESS.value,
        "changed": True,
        "notified": True,
    }
    row = db_session.execute(
        select(Notification).where(Notification.complaint_id == complaint.id)
    ).scalar_one()
    assert row.kind is NotificationKind.IN_PROGRESS


def test_resolving_without_the_after_photo_is_refused(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
    db_session: Session,
) -> None:
    staff = citizen_factory(UserRole.WARD_ENGINEER)
    complaint = make_complaint(db_session, citizen, wards[1], status=ComplaintStatus.IN_PROGRESS)

    response = client.post(
        f"/admin/complaints/{complaint.id}/status",
        json={"status": "resolved"},
        headers=bearer(staff),
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "after_photo_required"
    assert complaint.status is ComplaintStatus.IN_PROGRESS


def test_resolving_sends_the_signed_after_photo_link(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
    db_session: Session,
    media_storage: RecordingMediaStorage,
) -> None:
    staff = citizen_factory(UserRole.WARD_ENGINEER)
    complaint = make_complaint(db_session, citizen, wards[1], status=ComplaintStatus.IN_PROGRESS)
    _citizen_with_phone(db_session, citizen, locale="en")
    register_device_token(db_session, citizen, token=TOKEN, platform="android")
    key = f"complaints/{complaint.id}/after/00.jpg"
    media_storage.put(key, b"jpeg", "image/jpeg")

    response = client.post(
        f"/admin/complaints/{complaint.id}/status",
        json={"status": "resolved", "after_photo_key": key},
        headers=bearer(staff),
    )

    assert response.status_code == 200
    row = db_session.execute(
        select(Notification).where(Notification.complaint_id == complaint.id)
    ).scalar_one()
    assert row.kind is NotificationKind.RESOLVED
    assert f"memory://{key}" in row.body


def test_reopening_restarts_the_clock_and_notifies(
    client: TestClient,
    citizen: User,
    citizen_factory: Callable[..., User],
    wards: dict[int, int],
    db_session: Session,
) -> None:
    staff = citizen_factory(UserRole.WARD_ENGINEER)
    complaint = make_complaint(
        db_session,
        citizen,
        wards[1],
        status=ComplaintStatus.RESOLVED,
        after_photo_url="complaints/1/after/00.jpg",
        sla_due_at=utcnow() - timedelta(days=3),
    )
    _citizen_with_phone(db_session, citizen, locale="en")
    register_device_token(db_session, citizen, token=TOKEN, platform="android")

    response = client.post(
        f"/admin/complaints/{complaint.id}/status",
        json={"status": "reopened", "note": "problem came back"},
        headers=bearer(staff),
    )

    assert response.status_code == 200
    assert complaint.status is ComplaintStatus.REOPENED
    assert complaint.sla_due_at is not None
    assert complaint.sla_due_at > utcnow()
    row = db_session.execute(
        select(Notification).where(Notification.complaint_id == complaint.id)
    ).scalar_one()
    assert row.kind is NotificationKind.REOPENED
