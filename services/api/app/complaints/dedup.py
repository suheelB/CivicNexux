"""De-duplication: detecting a repeat report of the same problem.

A second report of the same problem is still evidence - it tells the corporation
how many people are affected - so it is not thrown away. It becomes a row with
``status = duplicate`` and ``duplicate_of`` pointing at the original, and the
original's ``affected_count`` goes up. Dispatch and SLA only ever follow the
original, which is why duplicates never queue an AI job of their own.

The window is deliberately small (30 m, 14 days, same category) so two different
problems on the same street corner stay separate tickets.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import cast, func, select
from sqlalchemy.orm import Session

from app.auth.clock import utcnow
from app.models.complaint import Complaint
from app.models.enums import ComplaintCategory, ComplaintStatus

# Terminal states: a rejected or duplicate report is not a valid merge target.
_NOT_A_TARGET = (ComplaintStatus.DUPLICATE, ComplaintStatus.REJECTED)


def find_duplicate(
    session: Session,
    *,
    category: ComplaintCategory,
    ward_id: int,
    latitude: float,
    longitude: float,
    radius_m: int,
    window_days: int,
) -> Complaint | None:
    """Return the closest open complaint that this report duplicates.

    Args:
        session: Open database session.
        category: Category of the new report; must match exactly.
        ward_id: Ward containing the new report; narrows the index scan.
        latitude: New report latitude.
        longitude: New report longitude.
        radius_m: Maximum distance in metres (30 by default).
        window_days: How far back to look, in days (14 by default).

    Returns:
        Complaint | None: The original complaint to link to, or ``None`` when this
        is a new problem.
    """
    from geoalchemy2 import Geography

    point = cast(func.ST_SetSRID(func.ST_MakePoint(longitude, latitude), 4326), Geography)
    since = utcnow() - timedelta(days=window_days)

    return session.execute(
        select(Complaint)
        .where(
            Complaint.category == category,
            Complaint.ward_id == ward_id,
            Complaint.duplicate_of.is_(None),
            Complaint.status.notin_(_NOT_A_TARGET),
            Complaint.created_at >= since,
            func.ST_DWithin(Complaint.location, point, radius_m),
        )
        .order_by(func.ST_Distance(Complaint.location, point), Complaint.id)
        .limit(1)
    ).scalar_one_or_none()
