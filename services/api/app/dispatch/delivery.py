"""Send one message on every available channel and record each attempt.

Both the complaint dispatch and the SLA notices need the same behaviour: pick the
addresses, count previous attempts, write a ``dispatch_log`` row, call the channel,
and schedule a retry with exponential backoff when it fails. Keeping that in one
function means an SLA warning and a complaint email can never drift apart in how
their failures are recorded.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.dispatch.channels import Channel, OutboundMessage
from app.models.dispatch import DispatchLog
from app.models.enums import DispatchChannel, DispatchPurpose, DispatchStatus


@dataclass(frozen=True, slots=True)
class Attempt:
    """One channel call and the log row it produced.

    Attributes:
        channel: Email or WhatsApp.
        attempt: 1-based attempt number for this complaint, purpose and channel.
        ok: Whether the provider accepted the message.
        recipient: Address used.
        error: Failure description, when ``ok`` is false.
        log_id: ``dispatch_log`` row that records this attempt.
    """

    channel: DispatchChannel
    attempt: int
    ok: bool
    recipient: str
    error: str | None
    log_id: int


def backoff_delay(attempt: int, settings: Settings) -> timedelta:
    """Return how long to wait after a failed attempt.

    Args:
        attempt: The attempt that just failed, 1-based.
        settings: Base delay and cap.

    Returns:
        timedelta: ``base * 2 ** (attempt - 1)``, capped at
        ``DISPATCH_BACKOFF_CAP_SECONDS``.
    """
    exponent = max(0, attempt - 1)
    seconds = settings.dispatch_backoff_base_seconds * (2**exponent)
    return timedelta(seconds=min(seconds, settings.dispatch_backoff_cap_seconds))


def attempts_so_far(
    session: Session,
    *,
    complaint_id: int,
    purpose: DispatchPurpose,
    channel: DispatchChannel,
) -> int:
    """Count the earlier attempts for one complaint, purpose and channel.

    Args:
        session: Open session.
        complaint_id: Complaint being sent.
        purpose: Dispatch, warning or escalation.
        channel: Channel being counted.

    Returns:
        int: Number of rows already written.
    """
    statement = (
        select(func.count())
        .select_from(DispatchLog)
        .where(
            DispatchLog.complaint_id == complaint_id,
            DispatchLog.purpose == purpose,
            DispatchLog.channel == channel,
        )
    )
    return int(session.execute(statement).scalar_one())


def deliver(
    session: Session,
    settings: Settings,
    channels: Sequence[Channel],
    *,
    complaint_id: int,
    department_id: int,
    purpose: DispatchPurpose,
    message_for: Callable[[Channel], OutboundMessage | None],
    now: datetime,
) -> list[Attempt]:
    """Send a message on every channel that has an address, logging each attempt.

    A channel whose ``message_for`` returns ``None`` has no address configured and is
    skipped without a log row, so "no WhatsApp number" does not look like a failure
    that needs five retries.

    Args:
        session: Open session; rows are added and flushed, not committed.
        settings: Retry policy (attempt cap, backoff) and channel configuration.
        channels: Channels to try.
        complaint_id: Complaint the message is about.
        department_id: Department the message is addressed to.
        purpose: Why the message is sent.
        message_for: Builds the message for a channel, or ``None`` to skip it.
        now: Current UTC time, injected so tests control the clock.

    Returns:
        list[Attempt]: One entry per channel that had an address.
    """
    attempts: list[Attempt] = []
    for channel in channels:
        message = message_for(channel)
        if message is None:
            continue

        number = (
            attempts_so_far(
                session, complaint_id=complaint_id, purpose=purpose, channel=channel.name
            )
            + 1
        )
        row = DispatchLog(
            complaint_id=complaint_id,
            department_id=department_id,
            channel=channel.name,
            purpose=purpose,
            status=DispatchStatus.PENDING,
            attempt=number,
            recipient=message.recipient,
        )
        session.add(row)
        session.flush()

        result = channel.send(message)
        if result.ok:
            row.status = DispatchStatus.SENT
            row.sent_at = now
            row.provider_message_id = result.provider_message_id
            row.next_attempt_at = None
        else:
            row.status = DispatchStatus.FAILED
            row.error = (result.error or "unknown send failure")[:1000]
            row.next_attempt_at = (
                now + backoff_delay(number, settings)
                if number < settings.dispatch_max_attempts
                else None
            )
        session.flush()

        attempts.append(
            Attempt(
                channel=channel.name,
                attempt=number,
                ok=result.ok,
                recipient=message.recipient,
                error=None if result.ok else row.error,
                log_id=row.id,
            )
        )
    return attempts
