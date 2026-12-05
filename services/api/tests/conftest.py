"""PostgreSQL fixtures for schema tests.

Schema tests need a live PostGIS server, so they run against a dedicated
``<database>_test`` database: it is created on demand, migrated with
``alembic upgrade head`` once per session, and every test works inside a
transaction that is rolled back afterwards. Nothing leaks into the development
database.

Point ``DATABASE_URL`` at a server before running the suite locally, for example
``postgresql+psycopg://civic:civic_local_dev@localhost:5433/civic_nexus`` (the dev
stack publishes PostgreSQL on 5433). Without a reachable server these tests are
skipped with an explicit reason instead of silently passing.
"""

from __future__ import annotations

import itertools
import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, cast

import pytest
from app.auth.phones import hash_phone
from app.auth.providers import RecordingOtpProvider
from app.auth.tokens import create_access_token
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.enums import UserRole
from app.models.user import User
from app.models.ward import Ward
from app.wards.loader import load_ward_features, upsert_wards
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, create_engine, select, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from tests.fakes import RecordingAnalysisQueue, RecordingMediaStorage

API_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
SAMPLE_WARDS = REPO_ROOT / "infra" / "data" / "davanagere_wards.geojson"


def _database_urls() -> tuple[URL, URL]:
    """Return (admin URL, test database URL) derived from ``DATABASE_URL``."""
    base = make_url(get_settings().database_url)
    if not base.database:
        raise RuntimeError("DATABASE_URL has no database name")
    return base.set(database="postgres"), base.set(database=f"{base.database}_test")


@pytest.fixture(scope="session")
def migrated_engine() -> Iterator[Engine]:
    """Create and migrate the test database, then yield an engine for it."""
    admin_url, test_url = _database_urls()
    try:
        admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
        with admin_engine.connect() as connection:
            exists = connection.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": test_url.database},
            ).scalar()
            if not exists:
                connection.execute(text(f'CREATE DATABASE "{test_url.database}"'))
    except OperationalError as exc:
        pytest.skip(f"PostgreSQL is not reachable at {admin_url!s}: {exc}")

    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=API_ROOT,
        env={
            **os.environ,
            "DATABASE_URL": test_url.render_as_string(hide_password=False),
        },
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"alembic upgrade head failed:\n{result.stderr}")

    engine = create_engine(test_url)
    try:
        yield engine
    finally:
        engine.dispose()


def api_test_settings() -> Settings:
    """Deterministic settings for API tests: short-lived tokens, mock OTP."""
    return Settings(
        environment="test",
        log_level="WARNING",
        otp_provider="mock",
        jwt_secret="test-only-jwt-secret-that-is-long-enough",
        phone_hash_pepper="test-only-pepper",
        phone_encryption_key="test-only-phone-key",
        consent_version="test-consent-v1",
        access_token_ttl_seconds=900,
        refresh_token_ttl_seconds=3600,
        otp_ttl_seconds=300,
        otp_max_attempts=5,
        otp_max_requests_per_hour=5,
        password_min_length=10,
    )


@pytest.fixture()
def otp_provider() -> RecordingOtpProvider:
    """Capture every OTP the API sends, so tests can read the code."""
    return RecordingOtpProvider()


def otp_provider_of(client: TestClient) -> RecordingOtpProvider:
    """Return the recording OTP provider attached to a test client."""
    # Starlette types `TestClient.app` as the raw ASGI callable, so cast to reach
    # the FastAPI instance this fixture stored the provider on.
    app: Any = cast(Any, client).app
    provider: RecordingOtpProvider = app.state.otp_provider
    return provider


@pytest.fixture()
def media_storage() -> RecordingMediaStorage:
    """In-memory object store, so uploads are asserted without MinIO."""
    return RecordingMediaStorage()


@pytest.fixture()
def analysis_queue() -> RecordingAnalysisQueue:
    """In-memory AI queue, so no broker is needed."""
    return RecordingAnalysisQueue()


@pytest.fixture()
def client(
    db_session: Session,
    otp_provider: RecordingOtpProvider,
    media_storage: RecordingMediaStorage,
    analysis_queue: RecordingAnalysisQueue,
) -> Iterator[TestClient]:
    """Test client wired to the rolled-back session and in-memory side effects."""
    settings = api_test_settings()
    app = create_app(
        settings,
        otp_provider=otp_provider,
        media_storage=media_storage,
        analysis_queue=analysis_queue,
    )

    def _override_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        client.app_settings = settings
        yield client


@pytest.fixture()
def citizen_factory(db_session: Session) -> Callable[..., User]:
    """Create distinct citizen accounts, each with a unique phone hash."""
    phones = itertools.count(1)

    def make(role: UserRole = UserRole.CITIZEN) -> User:
        phone = f"+9181921{next(phones):05d}"
        user = User(
            phone_hash=hash_phone(phone, api_test_settings().phone_hash_pepper),
            role=role,
            locale="en",
        )
        db_session.add(user)
        db_session.flush()
        return user

    return make


@pytest.fixture()
def citizen(citizen_factory: Callable[..., User]) -> User:
    """One citizen account."""
    return citizen_factory()


def bearer(user: User) -> dict[str, str]:
    """Return an ``Authorization`` header carrying a token for ``user``."""
    token, _ = create_access_token(user.id, user.role.value, api_test_settings())
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def wards(db_session: Session) -> dict[int, int]:
    """Load the three sample wards and return ``{ward_number: ward_id}``."""
    upsert_wards(db_session, load_ward_features(SAMPLE_WARDS))
    db_session.flush()
    rows = db_session.execute(select(Ward.ward_number, Ward.id)).all()
    return {int(number): int(ward_id) for number, ward_id in rows}


@pytest.fixture()
def db_session(migrated_engine: Engine) -> Iterator[Session]:
    """Yield a session whose work is rolled back when the test ends."""
    connection: Connection = migrated_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
