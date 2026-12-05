"""Time helpers.

Everything that compares timestamps uses this module, so a test can reason about
expiry without sleeping and production has one definition of "now" (UTC, aware).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta


def utcnow() -> datetime:
    """Return the current time as an aware UTC datetime."""
    return datetime.now(tz=UTC)


def seconds_from_now(seconds: int) -> datetime:
    """Return ``now + seconds`` in UTC.

    Args:
        seconds: Offset in seconds; negative values produce a past timestamp,
            which tests use to build expired rows.

    Returns:
        datetime: Aware UTC timestamp.
    """
    return utcnow() + timedelta(seconds=seconds)
