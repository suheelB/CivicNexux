"""The heuristic model's contract, measured against known synthetic scenes."""

from __future__ import annotations

from app.vision.heuristic import MODEL_VERSION, HeuristicVisionModel
from app.vision.types import CUE_NAMES, VisionCategory

from tests.images import garbage_photo, pothole_photo, wall_photo, water_photo

MODEL = HeuristicVisionModel()


def test_pothole_scene_is_detected_as_a_pothole() -> None:
    signal = MODEL.predict(pothole_photo())

    assert signal.detected is VisionCategory.POTHOLE
    assert signal.confidence >= 0.35
    assert signal.cue("size") >= 0.6
    assert signal.model_version == MODEL_VERSION


def test_garbage_scene_is_detected_as_garbage() -> None:
    signal = MODEL.predict(garbage_photo())

    assert signal.detected is VisionCategory.GARBAGE
    assert signal.cue("pile_volume") >= 0.5


def test_water_scene_is_detected_as_a_water_problem() -> None:
    signal = MODEL.predict(water_photo())

    assert signal.detected in {VisionCategory.WATER_LOGGING, VisionCategory.DRAINAGE}
    assert signal.cue("standing_water") > 0.0


def test_plain_wall_is_uninformative_with_no_confidence() -> None:
    signal = MODEL.predict(wall_photo())

    assert signal.detected is VisionCategory.OTHER
    assert signal.confidence < 0.35
    assert signal.cue("size") < 0.1


def test_every_cue_is_present_and_bounded() -> None:
    signal = MODEL.predict(pothole_photo())

    assert set(signal.cues) == set(CUE_NAMES)
    for value in signal.cues.values():
        assert 0.0 <= value <= 1.0


def test_predictions_are_deterministic() -> None:
    first = MODEL.predict(garbage_photo())
    second = MODEL.predict(garbage_photo())

    assert first.category_scores == second.category_scores
    assert first.cues == second.cues
    assert first.confidence == second.confidence
