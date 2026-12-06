"""The ONNX loader's failure modes and the model registry's choice."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from app.core.config import Settings
from app.vision.heuristic import HeuristicVisionModel
from app.vision.onnx_model import ModelError, OnnxVisionModel, load_labels
from app.vision.registry import DEFAULT_LABELS, ModelUnavailable, build_vision_model
from app.vision.types import VisionCategory


def settings(**overrides: object) -> Settings:
    """Return settings pointing at a non-existent model unless overridden."""
    values: dict[str, object] = {
        "environment": "test",
        "log_level": "WARNING",
        "vision_model": "auto",
        "onnx_model_path": "does/not/exist.onnx",
        "vision_fallback_to_heuristic": True,
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def test_labels_default_to_the_documented_order() -> None:
    assert load_labels("", DEFAULT_LABELS) == DEFAULT_LABELS
    assert DEFAULT_LABELS == (
        VisionCategory.POTHOLE,
        VisionCategory.ROAD_DAMAGE,
        VisionCategory.GARBAGE,
        VisionCategory.DRAINAGE,
        VisionCategory.WATER_LOGGING,
        VisionCategory.OTHER,
    )


def test_labels_can_come_from_a_file(tmp_path: Path) -> None:
    path = tmp_path / "labels.json"
    path.write_text(json.dumps(["garbage", "pothole"]), encoding="utf-8")

    assert load_labels(str(path), DEFAULT_LABELS) == (
        VisionCategory.GARBAGE,
        VisionCategory.POTHOLE,
    )


def test_unknown_label_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "labels.json"
    path.write_text(json.dumps(["pothole", "vandalism"]), encoding="utf-8")

    with pytest.raises(ModelError, match="unknown category"):
        load_labels(str(path), DEFAULT_LABELS)


def test_missing_label_file_is_refused() -> None:
    with pytest.raises(ModelError, match="label file not found"):
        load_labels("does/not/exist.json", DEFAULT_LABELS)


def test_missing_model_file_is_refused() -> None:
    with pytest.raises(ModelError, match="model file not found|onnxruntime is not installed"):
        OnnxVisionModel("does/not/exist.onnx", model_version="t", labels=DEFAULT_LABELS)


def test_auto_without_a_file_uses_the_heuristic_model() -> None:
    assert isinstance(build_vision_model(settings()), HeuristicVisionModel)


def test_explicit_heuristic_wins_even_when_a_model_exists(tmp_path: Path) -> None:
    model = tmp_path / "vision.onnx"
    model.write_bytes(b"not a real model")

    built = build_vision_model(
        settings(vision_model="heuristic", onnx_model_path=str(model), ai_model_version="v9")
    )

    assert isinstance(built, HeuristicVisionModel)


def test_broken_onnx_falls_back_when_allowed(tmp_path: Path) -> None:
    model = tmp_path / "vision.onnx"
    model.write_bytes(b"not a real model")

    built = build_vision_model(settings(vision_model="onnx", onnx_model_path=str(model)))

    assert isinstance(built, HeuristicVisionModel)


def test_broken_onnx_fails_loudly_in_a_deployment(tmp_path: Path) -> None:
    model = tmp_path / "vision.onnx"
    model.write_bytes(b"not a real model")

    with pytest.raises(ModelUnavailable):
        build_vision_model(
            settings(
                vision_model="onnx",
                onnx_model_path=str(model),
                vision_fallback_to_heuristic=False,
            )
        )


def test_unknown_model_kind_is_refused() -> None:
    with pytest.raises(ModelUnavailable, match="VISION_MODEL"):
        build_vision_model(settings(vision_model="magic"))
