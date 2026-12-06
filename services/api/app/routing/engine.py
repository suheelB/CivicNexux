"""Resolve a complaint to the department and officer that must act on it.

Precedence is *specificity first, priority second*:

1. a rule naming the category, the ward and the road owner;
2. a rule naming category + ward, category + owner, or ward + owner;
3. a rule naming one of the three;
4. a rule naming none (a catch-all row);
5. the ``departments.categories`` array seeded by migration ``0003``.

Rule 5 exists so a deployment whose routing table is still empty behaves exactly as
it did before chunk 6: the category's owning department is still found. Only a
category no department claims - or a complaint with no ward - has no route at all,
and that raises :class:`NoRoute` instead of guessing a mailbox.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.department import Department
from app.models.enums import ComplaintCategory
from app.models.routing import RoutingRule

#: Dimension of a routing rule that can be narrowed. Used for the specificity score.
_SELECTOR_FIELDS = ("category", "ward_id", "road_owner")


class NoRoute(LookupError):
    """Raised when no routing rule and no department covers a complaint.

    Attributes:
        category: The category that could not be routed.
        ward_id: Ward that was considered, when the complaint has one.
    """

    def __init__(self, category: ComplaintCategory, ward_id: int | None) -> None:
        """Record what could not be routed.

        Args:
            category: Category that no rule and no department claimed.
            ward_id: Ward of the complaint, if known.
        """
        self.category = category
        self.ward_id = ward_id
        super().__init__(
            f"no route for category {category.value!r} in ward {ward_id!r}; "
            "add a routing_rules row or a department that owns the category"
        )


@dataclass(frozen=True, slots=True)
class Route:
    """Where one complaint is sent.

    Attributes:
        department_id: Department that receives it.
        officer_id: Named officer, or ``None`` for the department inbox.
        rule_id: The routing rule that matched, or ``None`` for the department
            fallback. Kept so an event can show *why* a complaint went where it did.
        specificity: How many of category/ward/owner the winning rule narrowed; 0 for
            a catch-all rule and ``-1`` for the department fallback.
    """

    department_id: int
    officer_id: int | None
    rule_id: int | None
    specificity: int


def _specificity(rule: RoutingRule) -> int:
    """Count how many selector dimensions a rule constrains.

    Args:
        rule: Candidate rule.

    Returns:
        int: 0-3; higher means a narrower rule.
    """
    return sum(1 for field in _SELECTOR_FIELDS if getattr(rule, field) is not None)


def matching_rules(
    session: Session,
    *,
    category: ComplaintCategory,
    ward_id: int | None,
    road_owner: str | None,
) -> list[RoutingRule]:
    """Return the active rules that could apply, in precedence order.

    A rule that names a ward can only match a complaint whose ward is known, and the
    same holds for the road owner: an unknown value never matches a narrowed rule.

    Args:
        session: Open session.
        category: Complaint category.
        ward_id: Ward id, or ``None`` when the complaint has no ward.
        road_owner: Road-owner slug, or ``None`` when unknown.

    Returns:
        list[RoutingRule]: Best match first; empty when nothing matches.
    """
    statement = select(RoutingRule).where(
        RoutingRule.active.is_(True),
        or_(RoutingRule.category.is_(None), RoutingRule.category == category),
    )
    statement = statement.where(
        RoutingRule.ward_id.is_(None)
        if ward_id is None
        else or_(RoutingRule.ward_id.is_(None), RoutingRule.ward_id == ward_id)
    )
    statement = statement.where(
        RoutingRule.road_owner.is_(None)
        if road_owner is None
        else or_(RoutingRule.road_owner.is_(None), RoutingRule.road_owner == road_owner)
    )

    rules = list(session.execute(statement).scalars())
    rules.sort(key=lambda rule: (-_specificity(rule), -rule.priority, rule.id))
    return rules


def _department_for_category(session: Session, category: ComplaintCategory) -> Department | None:
    """Return the first active department whose ``categories`` array owns ``category``.

    Args:
        session: Open session.
        category: Category to look up.

    Returns:
        Department | None: The owning department, or ``None``.
    """
    # Departments are seeded by the dozen at most, so the membership test runs in
    # Python rather than with an ARRAY operator whose API changed in SQLAlchemy 2.1.
    departments = session.execute(select(Department).order_by(Department.id)).scalars()
    for department in departments:
        if category.value in department.categories:
            return department
    return None


def resolve_route(
    session: Session,
    *,
    category: ComplaintCategory,
    ward_id: int | None,
    road_owner: str | None = None,
) -> Route:
    """Pick the department (and officer) responsible for a complaint.

    Args:
        session: Open session.
        category: Complaint category.
        ward_id: Ward containing the complaint, or ``None``.
        road_owner: Road owner slug (``corporation``, ``pwd``, ...), or ``None``.

    Returns:
        Route: The most specific configured route, else the department fallback.

    Raises:
        NoRoute: Neither a rule nor a department covers the category.
    """
    rules = matching_rules(session, category=category, ward_id=ward_id, road_owner=road_owner)
    if rules:
        winner = rules[0]
        return Route(
            department_id=winner.department_id,
            officer_id=winner.officer_id,
            rule_id=winner.id,
            specificity=_specificity(winner),
        )

    department = _department_for_category(session, category)
    if department is None:
        raise NoRoute(category, ward_id)
    return Route(
        department_id=department.id,
        officer_id=None,
        rule_id=None,
        specificity=-1,
    )
