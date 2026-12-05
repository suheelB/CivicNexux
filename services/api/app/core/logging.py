"""Logging configuration.

Log records must never contain personal data (phone numbers, coordinates tied to
a person, photo contents). Callers log identifiers such as complaint ids only.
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
    # SQLAlchemy is chatty at INFO; its own settings decide query logging.
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
