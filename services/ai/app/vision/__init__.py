"""Vision models: the pluggable interface, the development stand-in and ONNX.

Import from this package rather than from the modules inside it, so a future model
kind only has to be wired up here.
"""

from __future__ import annotations

from app.vision.heuristic import HeuristicVisionModel
from app.vision.onnx_model import ModelError, OnnxVisionModel
from app.vision.preprocess import ImageRejected, decode_image
from app.vision.registry import DEFAULT_LABELS, ModelUnavailable, VisionModel, build_vision_model
from app.vision.types import CUE_NAMES, SeverityBand, VisionCategory, VisionSignal

__all__ = [
    "CUE_NAMES",
    "DEFAULT_LABELS",
    "HeuristicVisionModel",
    "ImageRejected",
    "ModelError",
    "ModelUnavailable",
    "OnnxVisionModel",
    "SeverityBand",
    "VisionCategory",
    "VisionModel",
    "VisionSignal",
    "build_vision_model",
    "decode_image",
]
