"""Routing: which department and officer own a complaint.

The table lives in :mod:`app.models.routing`; this package only resolves rows into a
:class:`app.routing.engine.Route`.
"""

from __future__ import annotations

from app.routing.engine import NoRoute, Route, matching_rules, resolve_route

__all__ = ["NoRoute", "Route", "matching_rules", "resolve_route"]
