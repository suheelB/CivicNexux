"""City context that raises severity without the photo knowing about it.

A broken patch of asphalt matters more outside a school gate than in a dead-end
lane, and a report that twenty neighbours have already filed is a different
problem from one nobody has noticed. Those are the four context features the
severity model accepts:

* distance to the nearest school, hospital and market (from the API's ``pois``
  table - the AI service never queries the database itself),
* the road class the complaint sits on,
* how many duplicate reports were merged into this one,
* how long the complaint has been open.

Everything is optional: a caller that has no POI data still gets a verdict, just
without the proximity points. That keeps the service usable while the corporation
is still assembling its facility list.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class RoadClass(StrEnum):
    """Road importance, as the corporation classifies it."""

    ARTERIAL = "arterial"
    COLLECTOR = "collector"
    LOCAL = "local"


class ContextFeatures(BaseModel):
    """Optional context the API sends with a photo.

    All fields default to "unknown": an absent distance earns no proximity points
    rather than an assumed one, and an unknown road class is neutral.
    """

    model_config = ConfigDict(extra="forbid")

    duplicate_count: int = Field(
        default=0,
        ge=0,
        description="How many duplicate reports were merged into this complaint.",
    )
    age_days: float = Field(
        default=0.0,
        ge=0,
        description="Days between the report and this analysis.",
    )
    road_class: RoadClass | None = Field(
        default=None,
        description="Road importance, when the corporation's road layer is available.",
    )
    near_school_m: float | None = Field(
        default=None, ge=0, description="Metres to the nearest school, if known."
    )
    near_hospital_m: float | None = Field(
        default=None, ge=0, description="Metres to the nearest hospital, if known."
    )
    near_market_m: float | None = Field(
        default=None, ge=0, description="Metres to the nearest market, if known."
    )
