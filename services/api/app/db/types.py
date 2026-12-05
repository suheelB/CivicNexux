"""Shared column types.

PostGIS geometry columns need ``geoalchemy2``; string enumerations use a plain
``VARCHAR`` plus a ``CHECK`` constraint instead of a PostgreSQL ``ENUM`` type.
Adding a value to a CHECK constraint is a normal migration, while altering an
enum type in place is not.
"""

from __future__ import annotations

from enum import StrEnum

import sqlalchemy as sa


def enum_column(enum_cls: type[StrEnum], name: str, length: int = 32) -> sa.Enum:
    """Return a ``VARCHAR`` + ``CHECK`` column type for a string enumeration.

    Args:
        enum_cls: A ``StrEnum`` whose **values** are the stored text.
        name: Constraint name, for example ``"complaint_category"``.
        length: Maximum stored length, generous enough for future values.

    Returns:
        sa.Enum: A non-native enum type that stores the member values.
    """
    return sa.Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        length=length,
        values_callable=lambda members: [str(member.value) for member in members],
    )
