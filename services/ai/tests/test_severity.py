"""Severity scoring: band boundaries, weights, context points and reason text."""

from __future__ import annotations

import pytest
from app.severity.context import ContextFeatures, RoadClass
from app.severity.reasons import PHRASES, render_reason
from app.severity.scoring import band_for, score_severity, vision_points
from app.vision.types import SeverityBand, VisionCategory, VisionSignal


def signal(
    category: VisionCategory,
    cues: dict[str, float],
    *,
    confidence: float = 0.9,
) -> VisionSignal:
    """Build a signal where ``category`` clearly wins."""
    scores = {member: 0.05 for member in VisionCategory}
    scores[category] = 0.9
    return VisionSignal(
        category_scores=scores,
        cues=cues,
        confidence=confidence,
        model_version="test",
    )


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (0, SeverityBand.LOW),
        (29, SeverityBand.LOW),
        (30, SeverityBand.MEDIUM),
        (59, SeverityBand.MEDIUM),
        (60, SeverityBand.HIGH),
        (84, SeverityBand.HIGH),
        (85, SeverityBand.CRITICAL),
        (100, SeverityBand.CRITICAL),
    ],
)
def test_band_boundaries(score: int, expected: SeverityBand) -> None:
    assert band_for(score) is expected


def test_pothole_vision_points_use_size_and_depth() -> None:
    pothole = signal(VisionCategory.POTHOLE, {"size": 1.0, "depth": 1.0})

    assert vision_points(pothole, VisionCategory.POTHOLE) == pytest.approx(100.0)


def test_garbage_leans_on_pile_volume_not_depth() -> None:
    full_pile = signal(VisionCategory.GARBAGE, {"pile_volume": 1.0, "depth": 0.0})
    deep_only = signal(VisionCategory.GARBAGE, {"pile_volume": 0.0, "depth": 1.0})

    # Garbage weights pile volume 0.75 and size 0.25; depth is not part of it,
    # so a full pile with no measurable size earns three quarters of the range.
    assert vision_points(full_pile, VisionCategory.GARBAGE) == pytest.approx(75.0)
    assert vision_points(deep_only, VisionCategory.GARBAGE) == pytest.approx(0.0)


def test_small_problem_without_context_is_low() -> None:
    small = signal(VisionCategory.POTHOLE, {"size": 0.1, "depth": 0.1})

    result = score_severity(small, ContextFeatures())

    assert result.score < 30
    assert result.band is SeverityBand.LOW
    assert result.components["proximity"] == 0.0


def test_context_features_raise_the_score() -> None:
    cues = {"size": 0.5, "depth": 0.5}
    plain = score_severity(signal(VisionCategory.POTHOLE, cues), ContextFeatures())
    urgent = score_severity(
        signal(VisionCategory.POTHOLE, cues),
        ContextFeatures(
            near_hospital_m=40.0,
            duplicate_count=4,
            age_days=10.0,
            road_class=RoadClass.ARTERIAL,
        ),
    )

    assert urgent.score > plain.score
    assert urgent.band is not SeverityBand.LOW
    assert urgent.components["proximity"] == pytest.approx(12.0)
    assert urgent.components["duplicates"] == pytest.approx(12.0)
    assert urgent.components["age"] == pytest.approx(4.0)
    assert urgent.components["road"] == pytest.approx(8.0)


def test_proximity_decays_with_distance_and_stops_at_300m() -> None:
    cues = {"size": 0.5, "depth": 0.5}
    near = score_severity(signal(VisionCategory.POTHOLE, cues), ContextFeatures(near_school_m=50))
    far = score_severity(signal(VisionCategory.POTHOLE, cues), ContextFeatures(near_school_m=280))
    beyond = score_severity(
        signal(VisionCategory.POTHOLE, cues), ContextFeatures(near_school_m=320)
    )

    assert near.components["proximity"] > far.components["proximity"] > 0
    assert beyond.components["proximity"] == 0.0


def test_score_never_exceeds_100() -> None:
    every_cue = ("size", "depth", "pile_volume", "overflow", "standing_water")
    everything = signal(VisionCategory.WATER_LOGGING, dict.fromkeys(every_cue, 1.0))
    context = ContextFeatures(
        near_hospital_m=0.0,
        near_school_m=0.0,
        near_market_m=0.0,
        duplicate_count=50,
        age_days=365,
        road_class=RoadClass.ARTERIAL,
    )

    result = score_severity(everything, context)

    assert result.score == 100
    assert result.band is SeverityBand.CRITICAL


def test_reason_codes_describe_the_defect_and_the_context() -> None:
    result = score_severity(
        signal(VisionCategory.GARBAGE, {"pile_volume": 0.9, "size": 0.8}),
        ContextFeatures(near_school_m=120.0, duplicate_count=2, road_class=RoadClass.COLLECTOR),
    )

    assert "heavy_pile" in result.reason_codes
    assert "near_school" in result.reason_codes
    assert "many_duplicates" in result.reason_codes
    assert "collector_road" in result.reason_codes


def test_reason_is_bilingual() -> None:
    english = render_reason(["large_defect", "near_school"], "en")
    kannada = render_reason(["large_defect", "near_school"], "kn")

    assert english == "The affected area is large; a school is close by."
    assert kannada.startswith("ಸಮಸ್ಯೆಯ")
    assert kannada.endswith(".")
    assert any(ord(character) > 0x0C80 for character in kannada)


def test_unknown_reason_codes_are_dropped() -> None:
    assert render_reason(["not_a_code"], "en") == ""
    assert render_reason([], "kn") == ""


def test_every_reason_phrase_exists_in_both_languages() -> None:
    for code, phrases in PHRASES.items():
        assert phrases["en"].strip(), code
        assert phrases["kn"].strip(), code
        assert any(ord(character) > 0x0C80 for character in phrases["kn"]), code


def test_unsupported_locale_is_refused() -> None:
    with pytest.raises(ValueError, match="unsupported locale"):
        render_reason(["large_defect"], "hi")
