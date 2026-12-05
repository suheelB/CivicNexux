"""Health endpoint tests for the AI service."""

from __future__ import annotations

from pathlib import Path

from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


def make_client(model_path: str) -> TestClient:
    """Build a test client with an explicit model path."""
    settings = Settings(
        environment="test",
        log_level="WARNING",
        app_version="0.1.0",
        onnx_model_path=model_path,
        ai_model_version="test",
    )
    return TestClient(create_app(settings))


def test_health_returns_ok_without_model() -> None:
    with make_client("does/not/exist.onnx") as client:
        response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "civic-nexus-ai"
    assert body["version"] == "0.1.0"
    assert body["model_version"] == "test"
    assert body["model_available"] is False


def test_health_reports_present_model(tmp_path: Path) -> None:
    model_file = tmp_path / "vision.onnx"
    model_file.write_bytes(b"not a real model")

    with make_client(str(model_file)) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["model_available"] is True
