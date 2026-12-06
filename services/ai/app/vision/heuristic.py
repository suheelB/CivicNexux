"""A deterministic stand-in for the trained vision model.

This is the development model, and it says so in every verdict it produces: its
``model_version`` is ``heuristic-1``. It measures four things a phone photo can
actually show - how much of the frame is very dark, how bright and how green the
clutter is, and how much of it is water-coloured - and maps those measurements
onto the six categories and the five severity cues.

Why it exists: the whole pipeline (upload -> Celery -> ``/analyze`` -> severity ->
database) has to be built and tested before a fine-tuned YOLOv8 or EfficientNet
file exists. This model lets that happen without a model binary in the repository
and without pretending the result is accurate.

It is **not** an accuracy stand-in. On real Davanagere photos it will be wrong
often; treat every verdict it produces as "needs manual review" until
``VISION_MODEL=onnx`` points at a trained file. ``docs/ML_PLAN.md`` covers how
that file is produced.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

from app.vision.types import CUE_NAMES, VisionCategory, VisionSignal

MODEL_VERSION = "heuristic-1"

#: Working resolution. 96x96 is enough to measure coverage and hue fractions and
#: keeps a verdict under a millisecond on a CPU core.
ANALYSIS_EDGE = 96
#: Frames darker than this (HSV value) count as "shadow or hole".
DARK_VALUE_MAX = 0.22
#: Frames brighter than this with almost no saturation count as "bright clutter".
BRIGHT_VALUE_MIN = 0.85
BRIGHT_SATURATION_MAX = 0.20
#: Hue windows in 0-1 HSV. Water is blue to cyan-blue, vegetation yellow-green to
#: green. The saturation floor keeps grey asphalt out of both.
WATER_HUE = (0.45, 0.72)
GREEN_HUE = (0.18, 0.45)
MIN_SATURATION = 0.22
#: Below this share of the frame, a category is not considered present at all.
#: ``other`` keeps this floor so a photo of a wall never scores zero everywhere.
OTHER_FLOOR = 0.30


def _ramp(value: float, low: float, high: float) -> float:
    """Map ``value`` from ``low``..``high`` onto 0..1, clamping outside.

    Args:
        value: Measured quantity.
        low: Value that maps to 0.
        high: Value that maps to 1 (must be greater than ``low``).

    Returns:
        float: Clamped, linear strength.
    """
    if high <= low:  # pragma: no cover - guards a constant typo
        raise ValueError("high must be greater than low")
    return float(min(1.0, max(0.0, (value - low) / (high - low))))


def _fraction(mask: np.ndarray) -> float:
    """Return the share of true pixels in a mask."""
    return float(np.count_nonzero(mask)) / float(mask.size)


class HeuristicVisionModel:
    """Cue extractor for development, with no learned weights.

    The class satisfies the same ``predict`` contract as the ONNX model, so
    swapping it in ``build_vision_model`` changes no caller.
    """

    model_version = MODEL_VERSION

    def predict(self, image: Image.Image) -> VisionSignal:
        """Measure one photo and return its category scores and cues.

        Args:
            image: Decoded RGB photo.

        Returns:
            VisionSignal: Deterministic scores, cues and confidence.
        """
        hsv = np.asarray(
            image.convert("HSV").resize((ANALYSIS_EDGE, ANALYSIS_EDGE)),
            dtype=np.float32,
        )
        hue = hsv[..., 0] / 255.0
        saturation = hsv[..., 1] / 255.0
        value = hsv[..., 2] / 255.0

        dark = _fraction(value < DARK_VALUE_MAX)
        bright = _fraction((value > BRIGHT_VALUE_MIN) & (saturation < BRIGHT_SATURATION_MAX))
        water = _fraction(
            (hue >= WATER_HUE[0]) & (hue <= WATER_HUE[1]) & (saturation > MIN_SATURATION)
        )
        green = _fraction(
            (hue >= GREEN_HUE[0]) & (hue <= GREEN_HUE[1]) & (saturation > MIN_SATURATION)
        )
        # Mean absolute gradient: high where edges are sharp, which is what a
        # broken edge or a pile looks like and a smooth wall does not.
        gradient_x = np.abs(np.diff(value, axis=1)).mean()
        gradient_y = np.abs(np.diff(value, axis=0)).mean()
        texture = float((gradient_x + gradient_y) / 2.0)

        size = _ramp(dark, 0.02, 0.30)
        depth = min(1.0, 0.55 * size + 0.45 * _ramp(texture, 0.015, 0.120))
        pile = _ramp(bright + green, 0.04, 0.45)
        overflow = _ramp(water, 0.02, 0.35)
        standing = _ramp(water, 0.05, 0.55)
        clutter = _ramp(bright + 0.6 * green, 0.03, 0.40)
        wet = min(1.0, 0.6 * overflow + 0.4 * standing)

        scores = {
            VisionCategory.POTHOLE: min(1.0, 0.72 * size + 0.28 * depth),
            VisionCategory.ROAD_DAMAGE: min(1.0, 0.60 * size + 0.40 * depth) * 0.92,
            VisionCategory.GARBAGE: min(1.0, 0.70 * pile + 0.30 * clutter),
            VisionCategory.DRAINAGE: min(1.0, 0.50 * overflow + 0.30 * depth + 0.20 * wet),
            VisionCategory.WATER_LOGGING: min(1.0, 0.80 * standing + 0.20 * overflow),
            VisionCategory.OTHER: OTHER_FLOOR,
        }
        # Confidence is measured over the real categories only. The ``other``
        # floor keeps the winner non-zero but must never make an empty frame look
        # certain, so a wall photo scores zero confidence and goes to review.
        named = (category for category in VisionCategory if category is not VisionCategory.OTHER)
        ranking = sorted((scores[category] for category in named), reverse=True)
        top = ranking[0] if ranking else 0.0
        second = ranking[1] if len(ranking) > 1 else 0.0
        confidence = min(1.0, 0.5 * top + 2.0 * (top - second))

        cues = dict(
            zip(
                CUE_NAMES,
                (size, depth, pile, overflow, standing),
                strict=True,
            )
        )
        return VisionSignal(
            category_scores=scores,
            cues=cues,
            confidence=confidence,
            model_version=self.model_version,
        )
