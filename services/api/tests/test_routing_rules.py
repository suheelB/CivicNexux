"""Routing rules: the most specific row wins, and nothing is guessed."""

from __future__ import annotations

import pytest
from app.models.enums import ComplaintCategory
from app.models.routing import RoutingRule
from app.routing.engine import NoRoute, matching_rules, resolve_route
from sqlalchemy import update
from sqlalchemy.orm import Session

from tests.chunk6_helpers import department, make_rule


def test_seeded_rules_route_each_category_to_its_department(
    db_session: Session, wards: dict[int, int]
) -> None:
    """Migration 0007 seeds one catch-all rule from ``departments.categories``."""
    expected = {
        ComplaintCategory.POTHOLE: "roads",
        ComplaintCategory.ROAD_DAMAGE: "roads",
        ComplaintCategory.GARBAGE: "health_sanitation",
        ComplaintCategory.DRAINAGE: "drainage",
        ComplaintCategory.WATER_LOGGING: "drainage",
    }
    for category, code in expected.items():
        route = resolve_route(db_session, category=category, ward_id=wards[1])
        assert route.department_id == department(db_session, code).id
        assert route.rule_id is not None
        assert route.specificity == 1


def test_a_ward_rule_beats_the_category_rule(db_session: Session, wards: dict[int, int]) -> None:
    drainage = department(db_session, "drainage")
    make_rule(
        db_session,
        category=ComplaintCategory.POTHOLE,
        ward_id=wards[1],
        department_id=drainage.id,
    )

    route = resolve_route(db_session, category=ComplaintCategory.POTHOLE, ward_id=wards[1])

    assert route.department_id == drainage.id
    assert route.specificity == 2


def test_category_plus_owner_beats_category_alone(
    db_session: Session, wards: dict[int, int]
) -> None:
    """A PWD road is not the Corporation's to fix, even for a pothole."""
    health = department(db_session, "health_sanitation")
    make_rule(
        db_session,
        category=ComplaintCategory.POTHOLE,
        road_owner="pwd",
        department_id=health.id,
    )

    route = resolve_route(
        db_session,
        category=ComplaintCategory.POTHOLE,
        ward_id=wards[1],
        road_owner="pwd",
    )

    assert route.department_id == health.id
    assert route.specificity == 2


def test_priority_breaks_a_specificity_tie(db_session: Session, wards: dict[int, int]) -> None:
    drainage = department(db_session, "drainage")
    health = department(db_session, "health_sanitation")
    by_ward = make_rule(db_session, ward_id=wards[1], department_id=drainage.id, priority=0)
    by_owner = make_rule(db_session, road_owner="pwd", department_id=health.id, priority=5)

    route = resolve_route(
        db_session,
        category=ComplaintCategory.GARBAGE,
        ward_id=wards[1],
        road_owner="pwd",
    )
    assert route.rule_id == by_owner.id
    assert route.department_id == health.id

    by_ward.priority = 9
    db_session.flush()
    route = resolve_route(
        db_session,
        category=ComplaintCategory.GARBAGE,
        ward_id=wards[1],
        road_owner="pwd",
    )
    assert route.rule_id == by_ward.id


def test_inactive_rule_is_ignored(db_session: Session, wards: dict[int, int]) -> None:
    drainage = department(db_session, "drainage")
    make_rule(
        db_session,
        category=ComplaintCategory.GARBAGE,
        ward_id=wards[2],
        department_id=drainage.id,
        priority=100,
        active=False,
    )

    route = resolve_route(db_session, category=ComplaintCategory.GARBAGE, ward_id=wards[2])

    assert route.department_id == department(db_session, "health_sanitation").id


def test_unknown_ward_does_not_match_a_ward_rule(
    db_session: Session, wards: dict[int, int]
) -> None:
    drainage = department(db_session, "drainage")
    make_rule(
        db_session,
        category=ComplaintCategory.POTHOLE,
        ward_id=wards[1],
        department_id=drainage.id,
    )

    route = resolve_route(db_session, category=ComplaintCategory.POTHOLE, ward_id=None)

    assert route.department_id == department(db_session, "roads").id


def test_unknown_road_owner_does_not_match_an_owner_rule(
    db_session: Session, wards: dict[int, int]
) -> None:
    health = department(db_session, "health_sanitation")
    make_rule(
        db_session,
        category=ComplaintCategory.POTHOLE,
        road_owner="pwd",
        department_id=health.id,
    )

    route = resolve_route(
        db_session,
        category=ComplaintCategory.POTHOLE,
        ward_id=wards[1],
        road_owner=None,
    )

    assert route.department_id == department(db_session, "roads").id


def test_department_fallback_when_no_rule_is_active(
    db_session: Session, wards: dict[int, int]
) -> None:
    db_session.execute(update(RoutingRule).values(active=False))
    db_session.flush()

    route = resolve_route(db_session, category=ComplaintCategory.GARBAGE, ward_id=wards[1])

    assert route.department_id == department(db_session, "health_sanitation").id
    assert route.rule_id is None
    assert route.specificity == -1


def test_no_route_raises_for_a_category_no_department_owns(
    db_session: Session, wards: dict[int, int]
) -> None:
    db_session.execute(update(RoutingRule).values(active=False))
    db_session.flush()

    with pytest.raises(NoRoute) as raised:
        resolve_route(db_session, category=ComplaintCategory.OTHER, ward_id=wards[1])

    assert raised.value.category is ComplaintCategory.OTHER
    assert raised.value.ward_id == wards[1]


def test_matching_rules_are_ordered_by_specificity(
    db_session: Session, wards: dict[int, int]
) -> None:
    drainage = department(db_session, "drainage")
    make_rule(
        db_session,
        category=ComplaintCategory.POTHOLE,
        ward_id=wards[1],
        road_owner="corporation",
        department_id=drainage.id,
    )

    rules = matching_rules(
        db_session,
        category=ComplaintCategory.POTHOLE,
        ward_id=wards[1],
        road_owner="corporation",
    )

    assert rules[0].road_owner == "corporation"
    assert rules[0].ward_id == wards[1]
