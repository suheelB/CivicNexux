"""Tests for the Alembic revision chain.

These only read the migration scripts, so they run without a database and still
catch the mistakes that break `alembic upgrade head` (two heads, no base, a
broken down_revision link).
"""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

API_ROOT = Path(__file__).resolve().parents[1]

EXPECTED_CHAIN = [
    "0001_enable_postgis",
    "0002_core_schema",
    "0003_seed_departments",
    "0004_auth_schema",
    "0005_complaint_submission",
    "0006_ai_analysis",
    "0007_routing_dispatch_sla",
    "0008_citizen_notifications",
    "0009_community_upvotes",
]


def _scripts() -> ScriptDirectory:
    """Return the revision scripts of services/api/migrations."""
    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "migrations"))
    return ScriptDirectory.from_config(config)


def test_single_head() -> None:
    assert len(_scripts().get_heads()) == 1


def test_single_base_revision() -> None:
    bases = [rev for rev in _scripts().walk_revisions() if rev.down_revision is None]
    assert len(bases) == 1


def test_revision_chain_is_linear_and_complete() -> None:
    oldest_first = [rev.revision for rev in _scripts().walk_revisions()][::-1]
    assert oldest_first == EXPECTED_CHAIN


def test_postgis_is_the_base_revision() -> None:
    oldest = list(_scripts().walk_revisions())[-1]
    assert oldest.revision == "0001_enable_postgis"


def test_head_is_the_community_schema() -> None:
    assert _scripts().get_current_head() == "0009_community_upvotes"
