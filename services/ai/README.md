# Civic Nexus AI service (`services/ai`)

Separate FastAPI microservice that verifies a photo's category and scores its
severity. Vision inference runs on ONNX Runtime when a trained file is configured
and on a deterministic heuristic stand-in otherwise. AI output is decision
support: the API stores it, an officer can override it, and every override is kept
for retraining.

## `POST /analyze`

Multipart request, JSON response. Not a public endpoint: when
`AI_INTERNAL_TOKEN` is set, every call must carry it as `X-Internal-Token`.

| Form field | Type | Notes |
| --- | --- | --- |
| `images` | 1-4 files | JPEG, PNG or WebP, 8 MB each after the API's own resize |
| `latitude`, `longitude` | float | WGS84; the geofence itself is the API's job |
| `category_claimed` | enum | `pothole`, `road_damage`, `garbage`, `drainage`, `water_logging`, `other` |
| `context` | JSON string, optional | `duplicate_count`, `age_days`, `road_class` (`arterial`/`collector`/`local`), `near_school_m`, `near_hospital_m`, `near_market_m` |

```bash
curl -s http://localhost:8100/analyze \
  -F images=@pothole.jpg \
  -F latitude=14.46 -F longitude=75.92 \
  -F category_claimed=pothole \
  -F 'context={"duplicate_count":2,"age_days":3,"near_school_m":80}'
```

```json
{
  "category_detected": "pothole",
  "category_match": true,
  "severity_band": "high",
  "score_0_100": 78,
  "reason": "The affected area is large; a school is close by.",
  "reason_kn": "ಸಮಸ್ಯೆಯ ವಿಸ್ತಾರ ದೊಡ್ಡದಾಗಿದೆ, ಶಾಲೆ ಸಮೀಪದಲ್ಲಿದೆ.",
  "reason_codes": ["large_defect", "near_school"],
  "confidence": 0.62,
  "model_version": "heuristic-1",
  "cues": {"size": 0.82, "depth": 0.61, "pile_volume": 0.0, "overflow": 0.0, "standing_water": 0.0},
  "components": {"vision": 76.2, "proximity": 7.4, "duplicates": 6.0, "age": 1.2, "road": 0.0}
}
```

Refusals use the API's `code` convention and never prose:

| Status | `detail.code` | When |
| --- | --- | --- |
| 401 | `invalid_internal_token` | the token is configured and missing or wrong |
| 422 | `no_images`, `too_many_images`, `image_empty`, `image_too_large`, `image_unreadable`, `invalid_coordinates`, `invalid_context` | input the service cannot analyse |
| 503 | `model_unavailable` | the configured model cannot be loaded |

A photo that does not match the claimed category is **not** an error: it returns
200 with `category_match: false` and a `category_mismatch` reason code, because a
citizen's report is never discarded for a wrong label. A photo the model cannot
read at all (`other` detection or confidence below `MIN_CONFIDENCE`) is answered
with `score_0_100: 50`, band `medium` and `manual_review_required` - never with a
guess.

## How a score is built

1. **Model** (`app/vision`) returns category scores and five cues: `size`,
   `depth`, `pile_volume`, `overflow`, `standing_water`. Tables live in
   `app/vision/types.py`.
2. **Severity** (`app/severity`) weights the cues per category - 0-100 - then adds
   context points: nearest school/hospital/market (up to 12, decaying to zero at
   300 m), duplicate reports (up to 12), days open (up to 8), road class (up to 8).
   Bands: 0-29 low, 30-59 medium, 60-84 high, 85-100 critical.
3. **Reason** is rendered from reason codes, in English and Kannada
   (`app/severity/reasons.py`), so the same verdict is readable in both languages.

Weights are policy, not model artefacts: they are constants in
`app/severity/scoring.py` and change without a retrain.

## Models

| `VISION_MODEL` | What runs |
| --- | --- |
| `auto` (default) | the ONNX file when `ONNX_MODEL_PATH` exists, else the heuristic model |
| `heuristic` | `heuristic-1`, the stand-in, even when a trained file exists |
| `onnx` | the trained file; a broken file falls back only when `VISION_FALLBACK_TO_HEURISTIC=true` |

`heuristic-1` measures dark coverage, bright clutter, vegetation and water colour.
It exists so the pipeline can be developed before a labelled dataset exists; it is
**not** accurate on real photos. `docs/ML_PLAN.md` covers what a real model needs
(500-1000 labelled images, per-class F1 and severity MAE gates, a quarterly retrain
loop fed by officer overrides).

The trained artefact is never committed. Mount it read-only and set
`ONNX_MODEL_PATH`, `AI_MODEL_VERSION`, `VISION_LABELS_PATH` (class order JSON) and
`VISION_FALLBACK_TO_HEURISTIC=false`. `GET /health` reports
`model_available: true` when the file is readable.

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `VISION_MODEL` | `auto` | which model kind to build |
| `ONNX_MODEL_PATH` | `/models/vision.onnx` | trained artefact |
| `AI_MODEL_VERSION` | `unversioned` | label stored with every verdict |
| `VISION_LABELS_PATH` | empty | class-order JSON; empty uses `app.vision.registry.DEFAULT_LABELS` |
| `VISION_FALLBACK_TO_HEURISTIC` | `true` | downgrade instead of failing |
| `MIN_CONFIDENCE` | `0.35` | below this, answer "needs manual review" |
| `AI_INTERNAL_TOKEN` | empty | shared secret for `X-Internal-Token` |
| `MAX_IMAGES_PER_REQUEST` | `4` | photos analysed per call |
| `MAX_IMAGE_BYTES` | `8388608` | per-file limit |

`AI_SERVICE_URL` is the API's side of the same conversation; the API worker reads
the same `AI_INTERNAL_TOKEN`, `AI_ANALYSIS_TIMEOUT_SECONDS` (20 s) and
`AI_MAX_IMAGES` (3).

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv/Scripts/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8100
```

The heuristic model needs no artefact, so a fresh install answers `/analyze`
immediately. ONNX Runtime is only imported when an ONNX model is actually built.

## Tests and lint

```bash
pytest -q
ruff check . && ruff format --check . && mypy
```

Tests generate their own photos (`tests/images.py`) instead of shipping binary
fixtures: a dark blob, litter, standing water and a plain wall. That keeps the
suite fast and makes a failure say what the model was looking at.
