"""Choosing which vision model a request runs on.

``VISION_MODEL`` decides:

* ``auto`` (default) - the ONNX file if ``VISION_MODEL_PATH`` exists, otherwise the
  heuristic model. This is what development uses.
* ``onnx`` - always the trained file; a missing or broken file is an error, unless
  ``VISION_FALLBACK_TO_HEURISTIC`` is true, which is the development default.
* ``heuristic`` - always the stand-in, even when a trained file is present.

The choice is made once per process per configuration and cached: loading an ONNX
session takes hundreds of milliseconds and must not happen per request. A
deployment that ships a real model sets ``VISION_FALLBACK_TO_HEURISTIC=false`` so a
broken artefact fails loudly instead of quietly downgrading to the stand-in.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from PIL import Image

from app.core.config import Settings
from app.vision.heuristic import HeuristicVisionModel
from app.vision.onnx_model import ModelError, OnnxVisionModel, load_labels
from app.vision.types import VisionCategory, VisionSignal

logger = logging.getLogger(__name__)

MODEL_KINDS = ("auto", "heuristic", "onnx")
#: Class order expected from a trained file, used when no label file is provided.
DEFAULT_LABELS: tuple[VisionCategory, ...] = (
    VisionCategory.POTHOLE,
    VisionCategory.ROAD_DAMAGE,
    VisionCategory.GARBAGE,
    VisionCategory.DRAINAGE,
    VisionCategory.WATER_LOGGING,
    VisionCategory.OTHER,
)


class VisionModel(Protocol):
    """Anything that can turn a photo into a :class:`VisionSignal`."""

    model_version: str

    def predict(self, image: Image.Image) -> VisionSignal:
        """Analyse one decoded photo."""
        ...


class ModelUnavailable(RuntimeError):
    """No usable model could be built for this configuration."""


@lru_cache(maxsize=4)
def _build_cached(kind: str, model_path: str, model_version: str, labels_path: str) -> VisionModel:
    """Build (and cache) one model for one configuration.

    Args:
        kind: ``heuristic`` or ``onnx``.
        model_path: ONNX artefact path.
        model_version: Version label stored with verdicts.
        labels_path: Optional class-order JSON file.

    Returns:
        VisionModel: The loaded model.

    Raises:
        ModelError: The ONNX artefact or label file could not be used.
    """
    if kind == "heuristic":
        return HeuristicVisionModel()
    labels = load_labels(labels_path, DEFAULT_LABELS)
    return OnnxVisionModel(model_path, model_version=model_version, labels=labels)


def build_vision_model(settings: Settings) -> VisionModel:
    """Return the model this configuration should use.

    Args:
        settings: AI service settings.

    Returns:
        VisionModel: A loaded, ready-to-predict model.

    Raises:
        ModelUnavailable: ``VISION_MODEL`` is unknown, or the ONNX file is unusable
            and fallback is disabled.
    """
    kind = settings.vision_model.strip().lower()
    if kind not in MODEL_KINDS:
        raise ModelUnavailable(f"VISION_MODEL must be one of {MODEL_KINDS}, got {kind!r}")

    model_exists = Path(settings.onnx_model_path).is_file()
    if kind == "auto":
        kind = "onnx" if model_exists else "heuristic"

    try:
        return _build_cached(
            kind,
            settings.onnx_model_path,
            settings.ai_model_version,
            settings.vision_labels_path,
        )
    except ModelError as exc:
        if kind == "onnx" and settings.vision_fallback_to_heuristic:
            logger.warning("vision model unusable (%s); using the heuristic model", exc)
            return _build_cached(
                "heuristic", settings.onnx_model_path, settings.ai_model_version, ""
            )
        raise ModelUnavailable(str(exc)) from exc
