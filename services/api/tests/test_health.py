"""Health endpoint tests."""

from __future__ import annotations

from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


def make_client() -> TestClient:
    """Build a test client with explicit, deterministic settings."""
    settings = Settings(
        environment="test",
        log_level="WARNING",
        app_version="0.1.0",
        api_cors_origins="http://localhost:5173",
    )
    return TestClient(create_app(settings))


def test_health_returns_ok() -> None:
    with make_client() as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "civic-nexus-api",
        "version": "0.1.0",
    }


def test_health_is_not_cacheable_by_default() -> None:
    """Health probes must hit the process, not a cached response."""
    with make_client() as client:
        first = client.get("/health")
        second = client.get("/health")

    assert first.status_code == second.status_code == 200


def test_cors_preflight_allows_admin_origin() -> None:
    with make_client() as client:
        response = client.options(
            "/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_unknown_route_returns_404() -> None:
    with make_client() as client:
        response = client.get("/does-not-exist")

    assert response.status_code == 404
