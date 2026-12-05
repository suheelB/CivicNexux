"""OTP delivery providers.

Production will use an SMS gateway. Until one is contracted, the console provider
prints the code to the API log (development only) and the recording provider keeps
codes in memory so tests can complete the flow without any network.

The interface is deliberately tiny: one method, one job.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Protocol

from app.auth.phones import mask_phone

logger = logging.getLogger(__name__)


class OtpProvider(Protocol):
    """Something that can deliver a one-time code to a phone number."""

    def send_code(self, phone: str, code: str, locale: str) -> None:
        """Deliver ``code`` to ``phone``.

        Args:
            phone: E.164 number.
            code: The one-time code.
            locale: ``en`` or ``kn``, for the message language.
        """
        ...


class ConsoleOtpProvider:
    """Development provider: log the code instead of sending an SMS.

    Never use outside development - the code lands in the log stream. The phone
    number is masked even here.
    """

    def send_code(self, phone: str, code: str, locale: str) -> None:
        """Log the code with a masked phone label."""
        logger.warning("DEV OTP for %s (locale=%s): %s", mask_phone(phone), locale, code)


class RecordingOtpProvider:
    """Test provider that keeps every message in memory."""

    def __init__(self) -> None:
        """Create an empty recorder."""
        self.messages: list[tuple[str, str, str]] = []

    def send_code(self, phone: str, code: str, locale: str) -> None:
        """Record the message."""
        self.messages.append((phone, code, locale))

    def last_code(self) -> str:
        """Return the most recently sent code.

        Raises:
            LookupError: Nothing has been sent yet.
        """
        if not self.messages:
            raise LookupError("no OTP has been recorded")
        return self.messages[-1][1]

    def codes(self) -> Sequence[str]:
        """Return every code sent, oldest first."""
        return [code for _, code, _ in self.messages]


def build_otp_provider(name: str) -> OtpProvider:
    """Return the provider named by ``OTP_PROVIDER``.

    Args:
        name: ``console`` or ``mock``.

    Returns:
        OtpProvider: The configured provider.

    Raises:
        ValueError: The name is unknown, so a typo cannot silently disable OTP.
    """
    match name.lower():
        case "console":
            return ConsoleOtpProvider()
        case "mock":
            return RecordingOtpProvider()
        case _:
            raise ValueError(f"unknown OTP provider {name!r}: use 'console' or 'mock'")
