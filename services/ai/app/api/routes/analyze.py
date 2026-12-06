"""``POST /analyze``: photo(s) plus coordinates in, category and severity out.

The endpoint is deliberately thin. Decoding and model choice happen in
:mod:`app.vision`; turning the signal into a score and a sentence happens in
:mod:`app.severity`. What lives here is the contract: input limits, the shape of a
refusal, and the rule that an uninformative photo must never be answered with a
confident verdict.

Three kinds of answer exist:

* **200 with a verdict** - including ``category_match: false``. A photo that shows
  garbage when the citizen chose "pothole" is a valid analysis, not an error; the
  API flags it for an officer instead of discarding the citizen's report.
* **422** for input the service cannot analyse (no photos, unreadable image,
  coordinates outside WGS84, malformed context).
* **503** when the configured model cannot be loaded. The API retries and then
  falls back to "medium, needs manual review".
"""

from __future__ import annotations

import json
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from PIL import Image
from pydantic import ValidationError

from app.api.schemas.analyze import AnalyzeResponse, ErrorBody
from app.core.config import Settings, get_settings
from app.severity.context import ContextFeatures
from app.severity.reasons import render_reason
from app.severity.scoring import band_for, score_severity
from app.vision.preprocess import ImageRejected, decode_image
from app.vision.registry import ModelUnavailable, VisionModel, build_vision_model
from app.vision.types import VisionCategory, VisionSignal

logger = logging.getLogger(__name__)

router = APIRouter(tags=["analysis"])

#: Score stored when the service cannot form a finding; the API turns this into
#: "medium, needs manual review" and keeps the citizen's report in the queue.
MANUAL_REVIEW_SCORE = 50


def require_internal_token(
    settings: Annotated[Settings, Depends(get_settings)],
    x_internal_token: Annotated[str | None, Header(alias="X-Internal-Token")] = None,
) -> None:
    """Refuse a request that does not carry the shared internal token.

    The AI service is not a public endpoint. When ``AI_INTERNAL_TOKEN`` is empty
    (development, and the compose default) the check is skipped; a deployment that
    sets it must use the same value in the API's worker.

    Args:
        settings: AI service settings.
        x_internal_token: Header sent by the API's Celery worker.

    Raises:
        HTTPException: 401 when a token is configured and missing or wrong.
    """
    expected = settings.ai_internal_token.strip()
    if not expected:
        return
    if not x_internal_token or x_internal_token != expected:
        raise HTTPException(
            status_code=401,
            detail={"code": "invalid_internal_token", "detail": "X-Internal-Token is required"},
        )


def get_vision_model(
    settings: Annotated[Settings, Depends(get_settings)],
) -> VisionModel:
    """Return the process-wide model, or refuse with 503.

    Args:
        settings: AI service settings.

    Returns:
        VisionModel: The configured model.

    Raises:
        HTTPException: 503 when the configured model cannot be loaded.
    """
    try:
        return build_vision_model(settings)
    except ModelUnavailable as exc:
        logger.error("vision model unavailable: %s", exc)
        raise HTTPException(
            status_code=503,
            detail={"code": "model_unavailable", "detail": "no usable vision model"},
        ) from exc


def _bad_request(code: str, detail: str) -> HTTPException:
    """Return a 422 with the shared error body."""
    return HTTPException(status_code=422, detail={"code": code, "detail": detail})


def _context_from_form(raw: str | None) -> ContextFeatures:
    """Parse the optional JSON context field.

    Args:
        raw: JSON object as a string, or ``None``.

    Returns:
        ContextFeatures: Parsed context, all defaults when absent.

    Raises:
        HTTPException: 422 when the field is not a JSON object of the expected shape.
    """
    if raw is None or not raw.strip():
        return ContextFeatures()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise _bad_request("invalid_context", "context must be a JSON object") from exc
    if not isinstance(parsed, dict):
        raise _bad_request("invalid_context", "context must be a JSON object")
    try:
        return ContextFeatures.model_validate(parsed)
    except ValidationError as exc:
        raise _bad_request("invalid_context", "context has an unexpected field or value") from exc


async def _decode_all(uploads: list[UploadFile], settings: Settings) -> list[Image.Image]:
    """Decode every upload, refusing the first unreadable one.

    Args:
        uploads: Files received with the request.
        settings: Provides the per-file byte limit.

    Returns:
        list[Image.Image]: One decoded RGB photo per upload.

    Raises:
        HTTPException: 422 carrying the upload's reason code.
    """
    decoded: list[Image.Image] = []
    for upload in uploads:
        data = await upload.read()
        try:
            decoded.append(decode_image(data, max_bytes=settings.max_image_bytes))
        except ImageRejected as exc:
            raise _bad_request(exc.code, str(exc)) from exc
    return decoded


def _best_signal(model: VisionModel, images: list[Image.Image]) -> VisionSignal:
    """Analyse every photo and keep the most confident verdict.

    A citizen often attaches a wide shot and a close-up. Averaging them blurs both;
    taking the most confident one matches what an officer does, which is to trust
    the clearer photo.

    Args:
        model: The vision model.
        images: Decoded photos, at least one.

    Returns:
        VisionSignal: The most confident signal.
    """
    signals = [model.predict(image) for image in images]
    return max(signals, key=lambda signal: signal.confidence)


def _verdict(
    signal: VisionSignal,
    context: ContextFeatures,
    claimed: VisionCategory,
    settings: Settings,
) -> AnalyzeResponse:
    """Turn a signal into the endpoint's answer.

    Args:
        signal: Model output.
        context: City context for the complaint.
        claimed: Category the citizen chose.
        settings: Provides the minimum confidence.

    Returns:
        AnalyzeResponse: Score, band, reasons and reason codes.
    """
    detected = signal.detected
    result = score_severity(signal, context)

    confident = signal.confidence >= settings.min_confidence
    informative = detected is not VisionCategory.OTHER
    match = confident and informative and detected is claimed

    codes = list(result.reason_codes)
    if not informative:
        codes.insert(0, "photo_uninformative")
    elif not confident:
        codes.insert(0, "low_confidence")
    elif detected is not claimed:
        codes.insert(0, "category_mismatch")

    score = result.score
    band = result.band
    if not informative or not confident:
        # Never present a guess as a finding. The API stores "medium" and marks the
        # complaint for manual review, exactly as it does when the model is down.
        score = MANUAL_REVIEW_SCORE
        band = band_for(score)
        codes = [*codes, "manual_review_required"]

    deduped = list(dict.fromkeys(codes))[:5]
    return AnalyzeResponse(
        category_detected=detected,
        category_match=match,
        severity_band=band,
        score_0_100=score,
        reason=render_reason(deduped, "en"),
        reason_kn=render_reason(deduped, "kn"),
        reason_codes=deduped,
        confidence=round(signal.confidence, 3),
        model_version=signal.model_version,
        cues={name: round(value, 3) for name, value in signal.cues.items()},
        components=result.components,
    )


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    responses={
        401: {"model": ErrorBody, "description": "Internal token missing or wrong"},
        422: {"model": ErrorBody, "description": "Unanalysable input"},
        503: {"model": ErrorBody, "description": "No usable model"},
    },
    summary="Verify a photo's category and score its severity",
    dependencies=[Depends(require_internal_token)],
)
async def analyze(
    images: Annotated[list[UploadFile], File(description="1-4 photos of the problem")],
    latitude: Annotated[float, Form(description="WGS84 latitude of the complaint")],
    longitude: Annotated[float, Form(description="WGS84 longitude of the complaint")],
    category_claimed: Annotated[VisionCategory, Form(description="Category the citizen chose")],
    settings: Annotated[Settings, Depends(get_settings)],
    model: Annotated[VisionModel, Depends(get_vision_model)],
    context: Annotated[str | None, Form(description="Optional JSON context object")] = None,
) -> AnalyzeResponse:
    """Analyse one complaint's photos.

    Args:
        images: One to four uploaded photos (JPEG, PNG or WebP).
        latitude: WGS84 latitude; the geofence itself is the API's job.
        longitude: WGS84 longitude.
        category_claimed: Category the citizen selected in the app.
        settings: Injected AI service settings.
        model: Injected vision model.
        context: Optional JSON object with duplicate count, age, road class and
            distance to the nearest school, hospital and market.

    Returns:
        AnalyzeResponse: Detected category, match flag, band, score and reasons.

    Raises:
        HTTPException: 422 for unusable input, 401 for a missing internal token,
            503 when no model can be loaded.
    """
    if not images:
        raise _bad_request("no_images", "at least one photo is required")
    if len(images) > settings.max_images_per_request:
        raise _bad_request(
            "too_many_images",
            f"at most {settings.max_images_per_request} photos are analysed per request",
        )
    if not -90.0 <= latitude <= 90.0 or not -180.0 <= longitude <= 180.0:
        raise _bad_request("invalid_coordinates", "coordinates are outside the WGS84 range")

    features = _context_from_form(context)
    decoded = await _decode_all(images, settings)
    signal = _best_signal(model, decoded)
    return _verdict(signal, features, category_claimed, settings)
