"""Logging configuration for the AI service.

Never log image bytes, coordinates, phone numbers or free-text complaint bodies:
they can identify a citizen. Log complaint ids and model versions instead.
"""

from __future__ import annotations

import logging

LOG_FORMAT = "%(asctime)s %(levelname)-8s %(name)s %(message)s"


def configure_logging(level: str = "INFO") -> None:
    """Configure root logging once, using a single plain-text format.

    Args:
        level: Logging level name, for example ``"INFO"`` or ``"DEBUG"``.
    """
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(level=numeric_level, format=LOG_FORMAT, force=True)
