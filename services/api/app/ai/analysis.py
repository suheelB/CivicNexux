"""The AI pass: gather context, call the service, store the verdict.

The Celery task is a thin wrapper around :func:`analyse_complaint` so the whole
pass can be tested without a broker, a MinIO or a running AI service.

What "store the verdict" means, exactly:

* ``complaints.category`` becomes the detected category - except when the model
  answered ``other``, because overwriting a citizen's choice with "unknown" would
  hide the one piece of information the AI could not provide;
* ``ai_score``, ``ai_severity`` and ``ai_reason`` are the queryable summary;
* ``ai_analysis`` keeps the full verdict (model version, confidence, cues, reason
  codes, context) for the retraining export;
* ``severity`` follows ``ai_severity`` only while no officer has set it;
* a matching verdict moves ``submitted`` to ``ai_verified``; a mismatch leaves the
  complaint ``submitted`` for a human, which is the whole point of decision
  support;
* either way an append-only event records what happened.

When the service cannot be reached the task retries with backoff. Once the budget
is spent the complaint is stored as **medium, needs manual review** - never left
without a severity, because a queue entry with no severity is a queue entry nobody
triages.
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Literal

import httpx
from geoalchemy2 import Geometry
from sqlalchemy import cast, func, select
from sqlalchemy.orm import Session

from app.ai.client import AiServiceError, post_analyze
from app.ai.schemas import AnalyzeResponse
from app.auth.clock import utcnow
from app.complaints.storage import MediaStorage
from app.core.config import Settings
from app.models.complaint import Complaint
from app.models.enums import ComplaintCategory, ComplaintStatus, EventType, PoiKind, Severity
from app.models.event import Event
from app.pois.loader import DEFAULT_RADIUS_M, nearest_poi_distances

logger = logging.getLogger(__name__)

#: Score stored when no verdict could be produced.
FALLBACK_SCORE = 50
FALLBACK_SEVERITY = Severity.MEDIUM
FALLBACK_REASON_EN = "AI analysis is unavailable; this report needs manual review."
# TODO(kn-review): confirm the Kannada fallback wording with the corporation.
FALLBACK_REASON_KN = "AI ವಿಶ್ಲೇಷಣೆ ಲಭ್ಯವಿಲ್ಲ; ಈ ದೂರನ್ನು ಅಧಿಕಾರಿ ಪರಿಶೀಲಿಸಬೇಕು."

AnalysisResult = Literal["analysed", "fallback", "retry", "missing", "skipped"]

_LATITUDE = func.ST_Y(cast(Complaint.location, Geometry))
_LONGITUDE = func.ST_X(cast(Complaint.location, Geometry))


@dataclass(frozen=True, slots=True)
class AnalysisContext:
    """Context features sent with the photos.

    Attributes:
        duplicate_count: Duplicate reports merged into this complaint.
        age_days: Days between the report and this analysis.
        near_school_m: Metres to the nearest school within the search radius.
        near_hospital_m: Metres to the nearest hospital.
        near_market_m: Metres to the nearest market.
    """

    duplicate_count: int
    age_days: float
    near_school_m: float | None = None
    near_hospital_m: float | None = None
    near_market_m: float | None = None

    def as_dict(self) -> dict[str, Any]:
        """Return the context as the JSON-friendly mapping the request carries."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class AnalysisOutcome:
    """What one AI pass did.

    Attributes:
        complaint_id: Complaint that was analysed.
        result: ``analysed``, ``fallback``, ``retry``, ``missing`` or ``skipped``.
        detail: Stable reason code when something went wrong.
    """

    complaint_id: int
    result: AnalysisResult
    detail: str = ""


def _load_subject(
    session: Session, complaint_id: int
) -> tuple[Complaint, float, float, datetime] | None:
    """Return the complaint, its decoded coordinates and when it was filed.

    ``created_at`` is selected explicitly: it is a server default, so a row that
    was just inserted does not carry it in memory until it is read back.
    """
    row = session.execute(
        select(
            Complaint,
            _LATITUDE.label("latitude"),
            _LONGITUDE.label("longitude"),
            Complaint.created_at,
        ).where(Complaint.id == complaint_id)
    ).first()
    if row is None:
        return None
    return row[0], float(row[1]), float(row[2]), row[3]


def _duplicate_count(session: Session, complaint_id: int) -> int:
    """Return how many reports have been merged into this complaint."""
    return int(
        session.execute(
            select(func.count())
            .select_from(Complaint)
            .where(Complaint.duplicate_of == complaint_id)
        ).scalar_one()
    )


def build_context(
    session: Session,
    complaint: Complaint,
    *,
    latitude: float,
    longitude: float,
    created_at: datetime | None = None,
) -> AnalysisContext:
    """Collect the context features for one complaint.

    Args:
        session: Open session.
        complaint: The complaint row.
        latitude: Complaint latitude.
        longitude: Complaint longitude.
        created_at: When the report was filed; defaults to the row's value.

    Returns:
        AnalysisContext: Duplicates, age and the three nearest-receptor distances.
    """
    distances = nearest_poi_distances(
        session, latitude=latitude, longitude=longitude, radius_m=DEFAULT_RADIUS_M
    )
    reported_at = created_at or complaint.created_at or utcnow()
    age_seconds = max(0.0, (utcnow() - reported_at).total_seconds())
    return AnalysisContext(
        duplicate_count=_duplicate_count(session, complaint.id),
        age_days=round(age_seconds / 86_400, 2),
        near_school_m=distances.get(PoiKind.SCHOOL),
        near_hospital_m=distances.get(PoiKind.HOSPITAL),
        near_market_m=distances.get(PoiKind.MARKET),
    )


def _photo_payload(
    storage: MediaStorage, complaint: Complaint, limit: int
) -> list[tuple[str, bytes]]:
    """Read at most ``limit`` photos for the complaint from object storage.

    Args:
        storage: Object store holding the complaint's media.
        complaint: Complaint whose photos to read.
        limit: Maximum number of photos to send.

    Returns:
        list[tuple[str, bytes]]: ``(key, bytes)`` for the photos that could be read.
    """
    payload: list[tuple[str, bytes]] = []
    for key in list(complaint.photo_urls)[:limit]:
        data = storage.get(key)
        if data:
            payload.append((key, data))
    return payload


def _append_event(
    session: Session,
    complaint: Complaint,
    *,
    event_type: EventType,
    payload: dict[str, Any],
    previous_status: ComplaintStatus | None = None,
) -> None:
    """Append one audit row for the AI pass (system event: no actor)."""
    session.add(
        Event(
            complaint_id=complaint.id,
            event_type=event_type,
            actor_id=None,
            actor_role=None,
            from_status=previous_status,
            to_status=complaint.status if previous_status is not None else None,
            payload=payload,
        )
    )


def _store_verdict(
    session: Session,
    complaint: Complaint,
    verdict: AnalyzeResponse,
    context: AnalysisContext,
    claimed: ComplaintCategory,
    photo_keys: list[str],
) -> None:
    """Write one analysed verdict to the complaint and its audit trail."""
    previous_status = complaint.status
    complaint.ai_score = verdict.score_0_100
    complaint.ai_severity = verdict.severity_band
    complaint.ai_reason = verdict.reason
    if complaint.severity is None:
        complaint.severity = verdict.severity_band
    # "other" means the model could not name the problem: keep what the citizen
    # chose instead of replacing it with nothing useful.
    if verdict.category_detected is not ComplaintCategory.OTHER:
        complaint.category = verdict.category_detected

    moved = False
    if verdict.category_match and complaint.status is ComplaintStatus.SUBMITTED:
        complaint.status = ComplaintStatus.AI_VERIFIED
        moved = True

    complaint.ai_analysis = {
        "outcome": "analysed",
        "model_version": verdict.model_version,
        "confidence": verdict.confidence,
        "category_claimed": claimed.value,
        "category_detected": verdict.category_detected.value,
        "category_match": verdict.category_match,
        "score_0_100": verdict.score_0_100,
        "severity_band": verdict.severity_band.value,
        "reason_en": verdict.reason,
        "reason_kn": verdict.reason_kn,
        "reason_codes": verdict.reason_codes,
        "cues": verdict.cues,
        "components": verdict.components,
        "context": context.as_dict(),
        "photo_keys": photo_keys,
    }

    _append_event(
        session,
        complaint,
        event_type=EventType.AI_ANALYZED,
        previous_status=previous_status if moved else None,
        payload={
            "model_version": verdict.model_version,
            "confidence": verdict.confidence,
            "category_claimed": claimed.value,
            "category_detected": verdict.category_detected.value,
            "category_match": verdict.category_match,
            "score_0_100": verdict.score_0_100,
            "severity_band": verdict.severity_band.value,
            "reason_codes": verdict.reason_codes,
            "duplicate_count": context.duplicate_count,
            "age_days": context.age_days,
        },
    )


def _store_fallback(session: Session, complaint: Complaint, detail: str) -> None:
    """Store "medium, needs manual review" after the retries are spent."""
    complaint.ai_score = FALLBACK_SCORE
    complaint.ai_severity = FALLBACK_SEVERITY
    complaint.ai_reason = FALLBACK_REASON_EN
    if complaint.severity is None:
        complaint.severity = FALLBACK_SEVERITY
    complaint.ai_analysis = {
        "outcome": "fallback",
        "detail": detail,
        "model_version": None,
        "score_0_100": FALLBACK_SCORE,
        "severity_band": FALLBACK_SEVERITY.value,
        "reason_en": FALLBACK_REASON_EN,
        "reason_kn": FALLBACK_REASON_KN,
        "reason_codes": ["manual_review_required"],
    }
    _append_event(
        session,
        complaint,
        event_type=EventType.AI_FALLBACK,
        payload={
            "detail": detail,
            "score_0_100": FALLBACK_SCORE,
            "severity_band": FALLBACK_SEVERITY.value,
        },
    )


def analyse_complaint(
    session: Session,
    storage: MediaStorage,
    settings: Settings,
    complaint_id: int,
    client: httpx.Client,
    *,
    retries_left: int = 0,
) -> AnalysisOutcome:
    """Run one AI pass for a complaint and store the result.

    Args:
        session: Open session; committed here on success.
        storage: Object store holding the complaint's photos.
        settings: AI URL, timeout, token and the photo limit per request.
        complaint_id: Complaint to analyse.
        client: HTTP client, injected so tests need no network.
        retries_left: Attempts the caller still has. Zero means "fall back now"
            instead of asking for another attempt.

    Returns:
        AnalysisOutcome: What happened, for the Celery task and the logs.
    """
    subject = _load_subject(session, complaint_id)
    if subject is None:
        logger.warning("analysis asked for missing complaint %s", complaint_id)
        return AnalysisOutcome(complaint_id, "missing")

    complaint, latitude, longitude, created_at = subject
    if complaint.status in (ComplaintStatus.DUPLICATE, ComplaintStatus.REJECTED):
        # A duplicate is evidence on the original; it is never analysed on its own.
        return AnalysisOutcome(complaint_id, "skipped", "not_analysable_status")

    photos = _photo_payload(storage, complaint, settings.ai_max_images)
    if not photos:
        _store_fallback(session, complaint, "no_photos")
        session.commit()
        return AnalysisOutcome(complaint_id, "fallback", "no_photos")

    claimed = complaint.category
    context = build_context(
        session, complaint, latitude=latitude, longitude=longitude, created_at=created_at
    )

    try:
        verdict = post_analyze(
            client,
            settings,
            latitude=latitude,
            longitude=longitude,
            category=claimed,
            context=context.as_dict(),
            photos=photos,
        )
    except AiServiceError as exc:
        if exc.retryable and retries_left > 0:
            logger.warning(
                "AI analysis of complaint %s failed (%s); %s attempt(s) left",
                complaint_id,
                exc.code,
                retries_left,
            )
            return AnalysisOutcome(complaint_id, "retry", exc.code)
        logger.warning(
            "AI analysis of complaint %s fell back to manual review: %s",
            complaint_id,
            exc.code,
        )
        _store_fallback(session, complaint, exc.code)
        session.commit()
        return AnalysisOutcome(complaint_id, "fallback", exc.code)

    _store_verdict(session, complaint, verdict, context, claimed, [key for key, _ in photos])
    session.commit()
    logger.info(
        "AI analysis stored for complaint %s: %s %s",
        complaint_id,
        verdict.category_detected.value,
        verdict.severity_band.value,
    )
    return AnalysisOutcome(complaint_id, "analysed")
