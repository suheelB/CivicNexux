"""Vocabulary and result types shared by every vision model.

The categories mirror ``app.models.enums.ComplaintCategory`` in the API service.
They are duplicated on purpose: the AI service is a separate deployable with its
own contract, and a change here must be a deliberate contract change, not a
silently shared import.

A model returns a :class:`VisionSignal` - a score per category plus the five
severity cues - and never a severity or a sentence. Turning a signal into a score
and a reason is :mod:`app.severity`, which keeps the model replaceable without
touching the scoring rules.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class VisionCategory(StrEnum):
    """What a photo can show. Values match the API's complaint categories."""

    POTHOLE = "pothole"
    ROAD_DAMAGE = "road_damage"
    GARBAGE = "garbage"
    DRAINAGE = "drainage"
    WATER_LOGGING = "water_logging"
    OTHER = "other"


class SeverityBand(StrEnum):
    """The four bands the API stores in ``complaints.ai_severity``."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


#: The five measurable severity cues. Each is a 0-1 strength, never a label:
#: ``size`` is how much of the frame the problem covers, ``depth`` how deep it
#: looks, ``pile_volume`` how much material has collected, ``overflow`` how far a
#: drain has spilled and ``standing_water`` how much water is sitting on the road.
CUE_NAMES: tuple[str, ...] = ("size", "depth", "pile_volume", "overflow", "standing_water")


@dataclass(frozen=True, slots=True)
class VisionSignal:
    """What one model saw in one photo.

    Attributes:
        category_scores: Strength per category, 0-1. Missing keys count as zero.
        cues: Severity cue strengths, 0-1, keyed by :data:`CUE_NAMES`.
        confidence: How sure the model is of the top category, 0-1.
        model_version: Label stored next to the verdict so a retrain can be
            traced; for example ``heuristic-1`` or the trained file's version.
    """

    category_scores: dict[VisionCategory, float]
    cues: dict[str, float]
    confidence: float
    model_version: str

    @property
    def detected(self) -> VisionCategory:
        """Return the best-scoring category.

        Ties are broken by the declaration order of :class:`VisionCategory`, so
        the same photo always produces the same answer.
        """
        best = VisionCategory.OTHER
        best_score = float(self.category_scores.get(VisionCategory.OTHER, 0.0))
        for category in VisionCategory:
            score = float(self.category_scores.get(category, 0.0))
            if score > best_score:
                best, best_score = category, score
        return best

    def cue(self, name: str) -> float:
        """Return one cue strength, treating an absent cue as zero.

        Args:
            name: One of :data:`CUE_NAMES`.

        Returns:
            float: The cue strength, 0-1.
        """
        return float(self.cues.get(name, 0.0))
