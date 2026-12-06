"""The AI pass: what the task stores, and what it does when the service is down.

Every test uses :class:`httpx.MockTransport`, so the suite needs no AI service and
no network while still exercising the real request the task builds.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from app.ai.analysis import FALLBACK_REASON_EN, FALLBACK_SCORE, analyse_complaint
from app.core.config import Settings
from app.models.complaint import Complaint
from app.models.enums import ComplaintCategory, ComplaintStatus, EventType, PoiKind, Severity
from app.models.event import Event
from app.models.poi import Poi
from app.models.user import User
from app.pois.loader import PoiFeature, upsert_pois
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tests.conftest import api_test_settings
from tests.fakes import RecordingMediaStorage
from tests.images import jpeg_bytes


def verdict(**overrides: Any) -> dict[str, Any]:
    """Return an AI response body, matching the service's contract."""
    body: dict[str, Any] = {
        "category_detected": "pothole",
        "category_match": True,
        "severity_band": "high",
        "score_0_100": 82,
        "reason": "The affected area is large; a school is close by.",
        "reason_kn": "ಸಮಸ್ಯೆಯ ವಿಸ್ತಾರ ದೊಡ್ಡದಾಗಿದೆ, ಶಾಲೆ ಸಮೀಪದಲ್ಲಿದೆ.",
        "reason_codes": ["large_defect", "near_school"],
        "confidence": 0.78,
        "model_version": "heuristic-1",
        "cues": {"size": 0.9, "depth": 0.7},
        "components": {"vision": 82.0},
    }
    body.update(overrides)
    return body


def http_client(handler: Any) -> httpx.Client:
    """Return a client whose transport is the given handler."""
    return httpx.Client(transport=httpx.MockTransport(handler))


def settings(**overrides: Any) -> Settings:
    """Return test settings with an explicit AI limit."""
    base = api_test_settings()
    return base.model_copy(update={"ai_max_images": 3, **overrides})


def make_complaint(
    session: Session,
    storage: RecordingMediaStorage,
    citizen: User,
    *,
    category: ComplaintCategory = ComplaintCategory.POTHOLE,
    photos: int = 1,
    status: ComplaintStatus = ComplaintStatus.SUBMITTED,
) -> Complaint:
    """Insert a complaint with real JPEG bytes in the fake store."""
    complaint = Complaint(
        user_id=citizen.id,
        location=func.ST_GeogFromText("SRID=4326;POINT(75.92 14.46)"),
        category=category,
        status=status,
        photo_urls=[],
        photo_meta=[],
    )
    session.add(complaint)
    session.flush()

    keys = []
    for index in range(photos):
        key = f"complaints/{complaint.id}/photo/{index:02d}.jpg"
        storage.put(key, jpeg_bytes(), "image/jpeg")
        keys.append(key)
    complaint.photo_urls = keys
    session.flush()
    return complaint


def events_for(session: Session, complaint_id: int) -> list[Event]:
    """Return the complaint's AI events, oldest first."""
    return list(
        session.execute(
            select(Event)
            .where(
                Event.complaint_id == complaint_id,
                Event.event_type.in_([EventType.AI_ANALYZED, EventType.AI_FALLBACK]),
            )
            .order_by(Event.id)
        ).scalars()
    )


@pytest.fixture()
def storage() -> RecordingMediaStorage:
    """Return an in-memory object store for the complaint's photos."""
    return RecordingMediaStorage()


def test_matching_verdict_is_stored_and_verified(
    db_session: Session, citizen: User, storage: RecordingMediaStorage
) -> None:
    complaint = make_complaint(db_session, storage, citizen)
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = request.content
        seen["url"] = str(request.url)
        return httpx.Response(200, json=verdict())

    with http_client(handler) as client:
        outcome = analyse_complaint(
            db_session, storage, settings(), complaint.id, client, retries_left=3
        )

    assert outcome.result == "analysed"
    assert seen["url"].endswith("/analyze")
    assert b"category_claimed" in seen["body"]
    assert b"%PDF" not in seen["body"]

    db_session.refresh(complaint)
    assert complaint.ai_score == 82
    assert complaint.ai_severity is Severity.HIGH
    assert complaint.severity is Severity.HIGH
    assert complaint.category is ComplaintCategory.POTHOLE
    assert complaint.status is ComplaintStatus.AI_VERIFIED
    assert complaint.ai_analysis["model_version"] == "heuristic-1"
    assert complaint.ai_analysis["category_match"] is True
    assert complaint.ai_analysis["reason_codes"] == ["large_defect", "near_school"]
    assert complaint.ai_analysis["photo_keys"] == complaint.photo_urls

    events = events_for(db_session, complaint.id)
    assert len(events) == 1
    assert events[0].event_type is EventType.AI_ANALYZED
    assert events[0].from_status is ComplaintStatus.SUBMITTED
    assert events[0].to_status is ComplaintStatus.AI_VERIFIED
    assert events[0].actor_id is None
    assert events[0].payload["model_version"] == "heuristic-1"


def test_mismatch_keeps_the_complaint_for_a_human(
    db_session: Session, citizen: User, storage: RecordingMediaStorage
) -> None:
    complaint = make_complaint(db_session, storage, citizen, category=ComplaintCategory.GARBAGE)

    body = verdict(category_match=False)
    with http_client(lambda request: httpx.Response(200, json=body)) as client:
        outcome = analyse_complaint(
            db_session, storage, settings(), complaint.id, client, retries_left=3
        )

    assert outcome.result == "analysed"
    db_session.refresh(complaint)
    assert complaint.status is ComplaintStatus.SUBMITTED
    assert complaint.category is ComplaintCategory.POTHOLE
    assert complaint.ai_analysis["category_claimed"] == "garbage"
    assert complaint.ai_analysis["category_match"] is False
    assert events_for(db_session, complaint.id)[0].to_status is None


def test_unknown_detection_does_not_overwrite_the_citizen_choice(
    db_session: Session, citizen: User, storage: RecordingMediaStorage
) -> None:
    complaint = make_complaint(db_session, storage, citizen, category=ComplaintCategory.DRAINAGE)
    body = verdict(
        category_detected="other",
        category_match=False,
        severity_band="medium",
        score_0_100=50,
        reason_codes=["photo_uninformative", "manual_review_required"],
    )

    with http_client(lambda request: httpx.Response(200, json=body)) as client:
        analyse_complaint(db_session, storage, settings(), complaint.id, client, retries_left=3)

    db_session.refresh(complaint)
    assert complaint.category is ComplaintCategory.DRAINAGE
    assert complaint.ai_severity is Severity.MEDIUM


def test_officer_override_is_not_overwritten(
    db_session: Session, citizen: User, storage: RecordingMediaStorage
) -> None:
    complaint = make_complaint(db_session, storage, citizen)
    complaint.severity = Severity.CRITICAL
    db_session.flush()

    with http_client(lambda request: httpx.Response(200, json=verdict())) as client:
        analyse_complaint(db_session, storage, settings(), complaint.id, client, retries_left=3)

    db_session.refresh(complaint)
    assert complaint.ai_severity is Severity.HIGH
    assert complaint.severity is Severity.CRITICAL


def test_retryable_failure_asks_for_another_attempt(
    db_session: Session, citizen: User, storage: RecordingMediaStorage
) -> None:
    complaint = make_complaint(db_session, storage, citizen)

    with http_client(lambda request: httpx.Response(503)) as client:
        outcome = analyse_complaint(
            db_session, storage, settings(), complaint.id, client, retries_left=2
        )

    assert outcome.result == "retry"
    assert outcome.detail == "ai_unavailable"
    db_session.refresh(complaint)
    assert complaint.ai_score is None
    assert events_for(db_session, complaint.id) == []


def test_spent_retries_fall_back_to_medium_manual_review(
    db_session: Session, citizen: User, storage: RecordingMediaStorage
) -> None:
    complaint = make_complaint(db_session, storage, citizen)

    with http_client(lambda request: httpx.Response(503)) as client:
        outcome = analyse_complaint(
            db_session, storage, settings(), complaint.id, client, retries_left=0
        )

    assert outcome.result == "fallback"
    db_session.refresh(complaint)
    assert complaint.ai_score == FALLBACK_SCORE == 50
    assert complaint.ai_severity is Severity.MEDIUM
    assert complaint.severity is Severity.MEDIUM
    assert complaint.ai_reason == FALLBACK_REASON_EN
    assert complaint.status is ComplaintStatus.SUBMITTED
    assert complaint.ai_analysis["outcome"] == "fallback"
    assert complaint.ai_analysis["reason_kn"].strip()

    event = events_for(db_session, complaint.id)[0]
    assert event.event_type is EventType.AI_FALLBACK
    assert event.payload["detail"] == "ai_unavailable"


def test_timeout_falls_back_too(
    db_session: Session, citizen: User, storage: RecordingMediaStorage
) -> None:
    complaint = make_complaint(db_session, storage, citizen)

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow", request=request)

    with http_client(handler) as client:
        outcome = analyse_complaint(
            db_session, storage, settings(), complaint.id, client, retries_left=0
        )

    assert outcome.result == "fallback"
    assert outcome.detail == "ai_timeout"
    db_session.refresh(complaint)
    assert complaint.ai_severity is Severity.MEDIUM


def test_refused_request_does_not_retry(
    db_session: Session, citizen: User, storage: RecordingMediaStorage
) -> None:
    complaint = make_complaint(db_session, storage, citizen)

    with http_client(lambda request: httpx.Response(422, json={"detail": "bad"})) as client:
        outcome = analyse_complaint(
            db_session, storage, settings(), complaint.id, client, retries_left=3
        )

    assert outcome.result == "fallback"
    assert outcome.detail == "ai_refused"


def test_complaint_without_readable_photos_falls_back(
    db_session: Session, citizen: User, storage: RecordingMediaStorage
) -> None:
    complaint = make_complaint(db_session, storage, citizen)
    storage.objects.clear()
    db_session.flush()

    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover - must not run
        raise AssertionError("the AI service must not be called without photos")

    with http_client(handler) as client:
        outcome = analyse_complaint(
            db_session, storage, settings(), complaint.id, client, retries_left=3
        )

    assert outcome.result == "fallback"
    assert outcome.detail == "no_photos"


def test_duplicate_is_never_analysed(
    db_session: Session, citizen: User, storage: RecordingMediaStorage
) -> None:
    complaint = make_complaint(db_session, storage, citizen, status=ComplaintStatus.DUPLICATE)

    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover - must not run
        raise AssertionError("a duplicate must not be analysed")

    with http_client(handler) as client:
        outcome = analyse_complaint(
            db_session, storage, settings(), complaint.id, client, retries_left=3
        )

    assert outcome.result == "skipped"


def test_missing_complaint_is_reported(db_session: Session, storage: RecordingMediaStorage) -> None:
    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover - must not run
        raise AssertionError("nothing to analyse")

    with http_client(handler) as client:
        outcome = analyse_complaint(db_session, storage, settings(), 999_999, client)

    assert outcome.result == "missing"


def test_context_carries_duplicates_age_and_poi_distances(
    db_session: Session, citizen: User, storage: RecordingMediaStorage
) -> None:
    complaint = make_complaint(db_session, storage, citizen)
    # 22 m north of the complaint.
    upsert_pois(
        db_session,
        [PoiFeature(PoiKind.SCHOOL, "Test School", "ಪರೀಕ್ಷಾ ಶಾಲೆ", 75.92, 14.4602)],
    )
    for _ in range(2):
        db_session.add(
            Complaint(
                user_id=citizen.id,
                location=func.ST_GeogFromText("SRID=4326;POINT(75.92 14.46)"),
                category=ComplaintCategory.POTHOLE,
                status=ComplaintStatus.DUPLICATE,
                duplicate_of=complaint.id,
                photo_urls=[],
                photo_meta=[],
            )
        )
    db_session.flush()
    assert db_session.execute(select(func.count()).select_from(Poi)).scalar_one() == 1

    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = request.content.decode("utf-8", errors="ignore")
        return httpx.Response(200, json=verdict())

    with http_client(handler) as client:
        analyse_complaint(db_session, storage, settings(), complaint.id, client, retries_left=3)

    # The multipart body carries the JSON context as a plain form field.
    assert '"duplicate_count": 2' in seen["body"]
    db_session.refresh(complaint)
    context = complaint.ai_analysis["context"]
    assert context["duplicate_count"] == 2
    assert context["near_school_m"] == pytest.approx(22.0, abs=2.0)
    assert context["near_hospital_m"] is None


def test_internal_token_is_sent_when_configured(
    db_session: Session, citizen: User, storage: RecordingMediaStorage
) -> None:
    complaint = make_complaint(db_session, storage, citizen)
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["token"] = request.headers.get("X-Internal-Token", "")
        return httpx.Response(200, json=verdict())

    with http_client(handler) as client:
        analyse_complaint(
            db_session,
            storage,
            settings(ai_internal_token="shared-secret"),
            complaint.id,
            client,
            retries_left=3,
        )

    assert seen["token"] == "shared-secret"


def test_analysis_payload_is_json_serialisable(
    db_session: Session, citizen: User, storage: RecordingMediaStorage
) -> None:
    """The stored verdict is JSONB, so it must survive a round trip."""
    complaint = make_complaint(db_session, storage, citizen)

    with http_client(lambda request: httpx.Response(200, json=verdict())) as client:
        analyse_complaint(db_session, storage, settings(), complaint.id, client, retries_left=3)

    db_session.refresh(complaint)
    assert json.loads(json.dumps(complaint.ai_analysis)) == complaint.ai_analysis
