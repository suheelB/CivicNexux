"""Severity scoring: a weighted mix of what the photo shows and where it is.

The score is the sum of two parts:

1. **Vision (0-100).** The category's cues, weighted, scaled to 0-100. A pothole
   leans on size and depth; garbage on pile volume; drainage on overflow and
   standing water.
2. **Context (0-40).** Proximity to the nearest sensitive receptor (up to 12),
   duplicate reports (up to 12), how long it has been open (up to 8) and road
   class (up to 8). A school 40 m away is worth more than one 400 m away, so the
   proximity term decays linearly to zero at 300 m.

Weights are provisional and deliberately in one place: they are a policy decision
for the corporation, not a model artefact. ``docs/ML_PLAN.md`` explains how officer
overrides turn into the next round of training data, and these constants are what
an evaluation run would tune first.

Bands: 0-29 low, 30-59 medium, 60-84 high, 85-100 critical.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.severity.context import ContextFeatures, RoadClass
from app.vision.types import CUE_NAMES, SeverityBand, VisionCategory, VisionSignal

#: How much each cue matters for each category. Keys must be cue names; the
#: weights of one category are normalised to 1 so the vision part stays 0-100.
CUE_WEIGHTS: Mapping[VisionCategory, Mapping[str, float]] = {
    VisionCategory.POTHOLE: {"size": 0.60, "depth": 0.40},
    VisionCategory.ROAD_DAMAGE: {"size": 0.55, "depth": 0.45},
    VisionCategory.GARBAGE: {"pile_volume": 0.75, "size": 0.25},
    VisionCategory.DRAINAGE: {"overflow": 0.55, "standing_water": 0.25, "depth": 0.20},
    VisionCategory.WATER_LOGGING: {"standing_water": 0.75, "size": 0.25},
    VisionCategory.OTHER: {"size": 0.50, "depth": 0.50},
}

#: Proximity: full points at 50 m, nothing from 300 m out. Kind weights follow
#: who is exposed - a hospital cannot move its patients, a market empties at night.
PROXIMITY_MAX_POINTS = 12.0
PROXIMITY_FULL_M = 50.0
PROXIMITY_ZERO_M = 300.0
POI_KIND_WEIGHTS: Mapping[str, float] = {"hospital": 1.00, "school": 0.85, "market": 0.70}
#: Distance attribute names on :class:`ContextFeatures`, with their kind.
POI_DISTANCE_FIELDS: Mapping[str, str] = {
    "near_hospital_m": "hospital",
    "near_school_m": "school",
    "near_market_m": "market",
}

DUPLICATE_POINTS_EACH = 3.0
DUPLICATE_MAX_POINTS = 12.0
AGE_POINTS_PER_DAY = 0.4
AGE_MAX_POINTS = 8.0
ROAD_CLASS_POINTS: Mapping[RoadClass, float] = {
    RoadClass.ARTERIAL: 8.0,
    RoadClass.COLLECTOR: 5.0,
    RoadClass.LOCAL: 2.0,
}

#: Band thresholds, highest first.
BAND_THRESHOLDS: tuple[tuple[int, SeverityBand], ...] = (
    (85, SeverityBand.CRITICAL),
    (60, SeverityBand.HIGH),
    (30, SeverityBand.MEDIUM),
    (0, SeverityBand.LOW),
)

#: Below this, "near" earns no points at all.
PROXIMITY_MIN_POINTS = 0.5
#: Cue values that produce a reason code.
LARGE_CUE = 0.60
DEEP_CUE = 0.60
PILE_CUE = 0.55
OVERFLOW_CUE = 0.55
STANDING_CUE = 0.45
#: Context values that produce a reason code.
NEAR_CODE_M = 200.0
DUPLICATE_CODE_COUNT = 1
AGE_CODE_DAYS = 3.0

#: Categories whose "size" cue means "a large damaged area".
_AREA_CATEGORIES = (
    VisionCategory.POTHOLE,
    VisionCategory.ROAD_DAMAGE,
    VisionCategory.WATER_LOGGING,
)


@dataclass(frozen=True, slots=True)
class SeverityResult:
    """The outcome of scoring one signal and its context.

    Attributes:
        score: 0-100, rounded.
        band: Bucket derived from ``score``.
        reason_codes: Machine-readable reasons, most important first.
        components: Points contributed by each part, for explainability and for
            the retraining export.
    """

    score: int
    band: SeverityBand
    reason_codes: tuple[str, ...]
    components: dict[str, float]


def band_for(score: int) -> SeverityBand:
    """Map a 0-100 score onto its band.

    Args:
        score: Clamped severity score.

    Returns:
        SeverityBand: The matching band.
    """
    for threshold, band in BAND_THRESHOLDS:
        if score >= threshold:
            return band
    return SeverityBand.LOW  # pragma: no cover - the last threshold is 0


def _clamped(value: float, low: float, high: float) -> float:
    """Return ``value`` clamped to ``low``..``high``."""
    return min(high, max(low, value))


def vision_points(signal: VisionSignal, category: VisionCategory) -> float:
    """Return the 0-100 vision contribution for one category.

    Args:
        signal: What the model saw.
        category: Category whose cue weights apply.

    Returns:
        float: Weighted cue strength scaled to 0-100.
    """
    weights = CUE_WEIGHTS.get(category, CUE_WEIGHTS[VisionCategory.OTHER])
    total = sum(weight for weight in weights.values()) or 1.0
    strength = sum(weights.get(cue, 0.0) * signal.cue(cue) for cue in CUE_NAMES)
    return _clamped(strength / total, 0.0, 1.0) * 100.0


def proximity_points(context: ContextFeatures) -> tuple[float, str | None]:
    """Return the proximity contribution and the receptor that earned it.

    Only the strongest single receptor counts: a school and a market next door to
    each other do not double the urgency of the same pothole.

    Args:
        context: Distances to the nearest sensitive receptors.

    Returns:
        tuple[float, str | None]: Points (0-12) and the winning ``poi`` kind.
    """
    best_points = 0.0
    best_kind: str | None = None
    for field_name, kind in POI_DISTANCE_FIELDS.items():
        distance = getattr(context, field_name)
        if distance is None or distance > PROXIMITY_ZERO_M:
            continue
        strength = _clamped(
            (PROXIMITY_ZERO_M - distance) / (PROXIMITY_ZERO_M - PROXIMITY_FULL_M), 0.0, 1.0
        )
        points = PROXIMITY_MAX_POINTS * POI_KIND_WEIGHTS[kind] * strength
        if points > best_points:
            best_points, best_kind = points, kind
    if best_points < PROXIMITY_MIN_POINTS:
        return 0.0, None
    return round(best_points, 2), best_kind


def _defect_codes(category: VisionCategory, signal: VisionSignal) -> list[str]:
    """Return the reason codes describing the defect itself."""
    codes: list[str] = []
    if category in _AREA_CATEGORIES and signal.cue("size") >= LARGE_CUE:
        codes.append("large_defect")
    if (
        category in (VisionCategory.POTHOLE, VisionCategory.ROAD_DAMAGE)
        and signal.cue("depth") >= DEEP_CUE
    ):
        codes.append("deep_defect")
    if category is VisionCategory.GARBAGE and signal.cue("pile_volume") >= PILE_CUE:
        codes.append("heavy_pile")
    if category is VisionCategory.DRAINAGE and signal.cue("overflow") >= OVERFLOW_CUE:
        codes.append("overflowing_drain")
    if (
        category in (VisionCategory.DRAINAGE, VisionCategory.WATER_LOGGING)
        and signal.cue("standing_water") >= STANDING_CUE
        and "standing_water" not in codes
    ):
        codes.append("standing_water")
    return codes


def score_severity(signal: VisionSignal, context: ContextFeatures) -> SeverityResult:
    """Combine a vision signal and city context into a score, band and reasons.

    Args:
        signal: Category and cue strengths from the vision model.
        context: Proximity, road class, duplicates and age.

    Returns:
        SeverityResult: Score, band, reason codes and the point breakdown.
    """
    category = signal.detected
    vision = vision_points(signal, category)
    proximity, receptor = proximity_points(context)
    duplicates = min(DUPLICATE_MAX_POINTS, DUPLICATE_POINTS_EACH * context.duplicate_count)
    age = min(AGE_MAX_POINTS, AGE_POINTS_PER_DAY * context.age_days)
    road = ROAD_CLASS_POINTS.get(context.road_class, 0.0) if context.road_class else 0.0

    score = int(round(_clamped(vision + proximity + duplicates + age + road, 0.0, 100.0)))
    band = band_for(score)

    codes = _defect_codes(category, signal)
    receptor_distance: float | None = (
        getattr(context, f"near_{receptor}_m") if receptor is not None else None
    )
    if receptor is not None and receptor_distance is not None and receptor_distance <= NEAR_CODE_M:
        codes.append(f"near_{receptor}")
    if context.duplicate_count >= DUPLICATE_CODE_COUNT:
        codes.append("many_duplicates")
    if context.age_days >= AGE_CODE_DAYS:
        codes.append("long_open")
    if context.road_class is RoadClass.ARTERIAL:
        codes.append("arterial_road")
    elif context.road_class is RoadClass.COLLECTOR:
        codes.append("collector_road")
    if band is SeverityBand.CRITICAL:
        codes.append("immediate_danger")

    components = {
        "vision": round(vision, 2),
        "proximity": proximity,
        "duplicates": round(duplicates, 2),
        "age": round(age, 2),
        "road": round(road, 2),
    }
    return SeverityResult(score=score, band=band, reason_codes=tuple(codes), components=components)
