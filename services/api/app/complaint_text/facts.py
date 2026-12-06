"""The facts a complaint letter must state exactly as recorded.

The letter is sent to a corporation department and is quoted back by citizens on the
phone, so its numbers are load-bearing: the complaint id, the ward, the coordinates,
the map link and the severity must match the database row. This module is the single
place that decides how each of them is written, so the template that prints a
coordinate and the validator that re-checks a polished letter can never disagree
about the exact characters.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.complaint_text.routing import DepartmentContact
from app.models.enums import ComplaintCategory, Severity

IST = timezone(timedelta(hours=5, minutes=30), "IST")
"""India Standard Time.

India has one zone and no daylight saving, so a fixed offset avoids depending on the
IANA database being present (it is not, on a plain Windows install).
"""

#: Decimal places used for every coordinate in a letter. Five decimals is about one
#: metre at this latitude, which is what a field engineer needs to find the spot.
COORDINATE_DECIMALS = 5

GOOGLE_MAPS_URL = "https://www.google.com/maps/search/?api=1&query={latitude},{longitude}"

DESCRIPTION_MISSING_EN = "The citizen did not add a description."
DESCRIPTION_MISSING_KN = "ನಾಗರಿಕರು ವಿವರಣೆಯನ್ನು ನೀಡಿಲ್ಲ."  # TODO(kn-review)


@dataclass(frozen=True, slots=True)
class BilingualText:
    """One message in English and in Kannada.

    Attributes:
        en: English text.
        kn: Kannada text in Kannada script.
    """

    en: str
    kn: str

    def for_locale(self, locale: str) -> str:
        """Return the Kannada text for a ``kn`` locale and English otherwise.

        Args:
            locale: BCP-47 tag or a plain ``en``/``kn`` code.

        Returns:
            str: The matching text.
        """
        return self.kn if locale.lower().startswith("kn") else self.en


@dataclass(frozen=True, slots=True)
class ComplaintFacts:
    """Everything a complaint letter states, already resolved to final values.

    The AI service and the officer who overrides it decide ``severity`` and
    ``severity_score``; this object only carries them, so a letter never re-derives
    a bucket and drifts from the dashboard.

    Attributes:
        complaint_id: Primary key of the complaint; the number citizens quote.
        category: Category the letter is written for.
        severity: Effective severity bucket (after any officer override).
        severity_score: Effective 0-100 score that belongs with ``severity``.
        latitude: WGS84 latitude in degrees.
        longitude: WGS84 longitude in degrees.
        ward_number: Official ward number, 1-45.
        ward_code: Short ward code such as ``W07``.
        ward_name_en: Ward name in English.
        ward_name_kn: Ward name in Kannada.
        department: Department the letter is addressed to.
        reported_at: When the complaint was filed; must carry a timezone.
        description: The citizen's own words, or ``None`` when they added none.
    """

    complaint_id: int
    category: ComplaintCategory
    severity: Severity
    severity_score: int
    latitude: float
    longitude: float
    ward_number: int
    ward_code: str
    ward_name_en: str
    ward_name_kn: str
    department: DepartmentContact
    reported_at: datetime
    description: str | None = None

    def __post_init__(self) -> None:
        """Reject facts that could not have come from a real complaint.

        Raises:
            ValueError: An identifier, score, coordinate, ward or timestamp is out of
                range, or the description is present but blank.
        """
        if self.complaint_id < 1:
            raise ValueError(f"complaint_id must be positive, got {self.complaint_id}")
        if not 0 <= self.severity_score <= 100:
            raise ValueError(f"severity_score must be within 0-100, got {self.severity_score}")
        if not -90.0 <= self.latitude <= 90.0:
            raise ValueError(f"latitude out of range: {self.latitude}")
        if not -180.0 <= self.longitude <= 180.0:
            raise ValueError(f"longitude out of range: {self.longitude}")
        if not 1 <= self.ward_number <= 45:
            raise ValueError(f"ward_number must be within 1-45, got {self.ward_number}")
        if not self.ward_code.strip():
            raise ValueError("ward_code must not be blank")
        if self.reported_at.tzinfo is None:
            raise ValueError("reported_at must be timezone-aware")
        if self.description is not None and not self.description.strip():
            raise ValueError("description must not be blank; pass None instead")

    @property
    def latitude_text(self) -> str:
        """Return the latitude as printed in the letter, to five decimals."""
        return f"{self.latitude:.{COORDINATE_DECIMALS}f}"

    @property
    def longitude_text(self) -> str:
        """Return the longitude as printed in the letter, to five decimals."""
        return f"{self.longitude:.{COORDINATE_DECIMALS}f}"

    @property
    def coordinates_text(self) -> str:
        """Return ``"<lat>, <lng>"`` exactly as the letter prints it."""
        return f"{self.latitude_text}, {self.longitude_text}"

    @property
    def maps_url(self) -> str:
        """Return the Google Maps link for this location."""
        return GOOGLE_MAPS_URL.format(latitude=self.latitude_text, longitude=self.longitude_text)

    @property
    def reported_on(self) -> str:
        """Return the report date as ``DD-MM-YYYY`` in India Standard Time."""
        return self.reported_at.astimezone(IST).strftime("%d-%m-%Y")

    @property
    def severity_text(self) -> str:
        """Return ``"<score>/100"`` as the letter prints it."""
        return f"{self.severity_score}/100"

    def ward_line(self, locale: str) -> str:
        """Return the ward as ``"Ward 7 - Name (W07)"``, Kannada word included.

        Args:
            locale: ``en`` or ``kn``; only the label changes, the number and code do
                not, so both letters point at the same row.

        Returns:
            str: The ward line for that locale.
        """
        label = "ವಾರ್ಡ್" if locale.lower().startswith("kn") else "Ward"
        name = self.ward_name_kn if locale.lower().startswith("kn") else self.ward_name_en
        return f"{label} {self.ward_number} - {name} ({self.ward_code})"

    def description_text(self, locale: str) -> str:
        """Return the citizen's description, or a placeholder when there is none.

        Args:
            locale: ``en`` or ``kn``.

        Returns:
            str: Trimmed description, or the localised "not provided" sentence.
        """
        if self.description is not None:
            return self.description.strip()
        return DESCRIPTION_MISSING_KN if locale.lower().startswith("kn") else DESCRIPTION_MISSING_EN
