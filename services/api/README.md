# Civic Nexus API (`services/api`)

FastAPI service for complaints, wards, media and the authority workflow.

Chunk 0 contains the application skeleton: configuration, logging, CORS and the
`/health` endpoint. Chunk 1 adds the database schema, the migrations, the three
department seed and the ward GeoJSON loader.

## Database schema (chunk 1)

| Table | Purpose |
| --- | --- |
| `wards` | 45 corporation wards; `geom` is `geometry(MultiPolygon, 4326)`, the geofence |
| `departments` | Department, the categories it owns, email and WhatsApp contacts |
| `users` | Citizens and staff; the phone number is stored only as a keyed hash |
| `officers` | Department staff, optionally linked to a user and a ward |
| `complaints` | The complaint itself; `location` is `geography(Point, 4326)` |
| `events` | Append-only audit of every state change (triggers reject UPDATE/DELETE/TRUNCATE) |
| `dispatch_log` | Every delivery attempt to a department, kept per attempt |
| `severity_overrides` | Officer corrections of the AI severity, kept for retraining |
| `sla_rules` | Resolution deadline in hours per category and severity |

Indexes: GiST on `wards.geom` and `complaints.location`, btree on
`complaints.status`, `complaints.ward_id`, `complaints.created_at` (plus the
foreign-key indexes the workflow needs).

Enumeration columns are `VARCHAR` + `CHECK` rather than PostgreSQL `ENUM` types,
so adding a value is an ordinary migration.

## Running the migrations

```bash
make migrate                    # docker compose run --rm api alembic upgrade head
bash scripts/dev.sh migrate     # same, without GNU make

# down and up again
docker compose run --rm api alembic downgrade 0002_core_schema
docker compose run --rm api alembic downgrade base
docker compose run --rm api alembic upgrade head
```

`0001_enable_postgis` creates the extension, `0002_core_schema` creates the nine
tables, indexes and triggers, `0003_seed_departments` inserts the three
departments (Roads and Engineering, Health and Sanitation, Drainage/UGD).

## Loading wards

```bash
make wards        # bash scripts/dev.sh wards
```

The loader reads `infra/data/davanagere_wards.geojson` (mounted read-only at
`/data` in the container), validates every polygon with `ST_IsValid`, and upserts
on `ward_number`, so it is safe to re-run with a corrected file. Today the file
holds three sample wards; see `infra/data/README.md` for where the real 45-ward
boundary file comes from.

## Authentication and RBAC (chunk 2)

Two login paths, six roles, one guard.

| Who | Login | Second factor |
| --- | --- | --- |
| Citizens | phone + OTP (`+91…`, E.164) | none |
| Ward engineer, sanitation, drainage, commissioner, super admin | email + Argon2id password | optional TOTP |

Routes:

| Route | Who | Notes |
| --- | --- | --- |
| `POST /auth/otp/request` | anyone | 202; 5 requests per phone per hour, then 429 with `Retry-After` |
| `POST /auth/otp/verify` | anyone | A code, plus `consent_version`, returns tokens and creates the citizen |
| `POST /auth/staff/login` | staff | `totp_required` / `totp_invalid` when a factor is enrolled |
| `POST /auth/refresh` | token holder | Rotates: the presented token is revoked and replaced |
| `POST /auth/logout` | token holder | Revokes one refresh token, always 204 |
| `GET /me` | authenticated | Own account; never the phone number |
| `DELETE /me` | authenticated | DPDP erasure: scrubs identity, revokes sessions |
| `POST /auth/totp/setup`, `/auth/totp/confirm` | staff | Enrol an authenticator app |
| `GET /admin/staff` | super admin, commissioner | Staff list |
| `POST /admin/staff` | super admin | Create a staff account (citizens refused) |

Authorisation is a dependency, not a check inside a handler:

```python
@router.get("/admin/staff", dependencies=[Depends(require_roles(UserRole.SUPER_ADMIN))])
```

`require_roles` 403s with the roles it wanted, so the dashboard can explain the
refusal. Nothing reads a role from the request body.

Security properties worth knowing:

- Phone numbers exist as a keyed SHA-256 (`users.phone_hash`) for lookup and a
  Fernet ciphertext (`users.phone_encrypted`) for notifications - never in clear.
- OTP codes are stored as `sha256(pepper:code)`; a wrong code increments
  `otp_challenges.attempts` and locks the challenge at 5.
- Rate limiting counts `otp_challenges` rows in the last hour: it survives a
  restart and works across processes, unlike an in-memory counter.
- Refresh tokens are random opaque values stored as a hash, so a database dump
  cannot be replayed; access tokens are short-lived HS256 JWTs.
- Consumers of the API read the error `code` (`otp_expired`, `role_forbidden`, ...)
  and translate it; the server never sends user-facing prose.

Bootstrap the first super admin (open registration is deliberately absent):

```bash
make staff m="--email commissioner@davanagerecity.example --role super_admin --password-stdin"
# or: bash scripts/dev.sh staff --email ... --role super_admin --password-stdin
```

In development `OTP_PROVIDER=console` writes codes to the API log with a masked
phone label; set a real SMS provider before any deployment.

## Complaints (chunk 3)

| Route | Who | Notes |
| --- | --- | --- |
| `POST /complaints` | citizen or staff | multipart: 1-3 photos, `category`, `latitude`, `longitude`, optional `accuracy_m`, `client_id`, `text`, `voice_note` |
| `GET /complaints/mine` | citizen | own reports, newest first, `limit`/`offset` |
| `GET /complaints/{id}` | owner or any staff | a citizen asking for someone else's gets 404, not 403 |
| `GET /public/complaints` | anonymous | anonymised, no photos/notes/owner, coordinates rounded to 3 decimals |

What happens on `POST /complaints`, in order:

1. **Idempotency** - the same `client_id` from the same citizen returns the stored
   complaint with **200** and writes nothing (not even an upload). A unique index
   on `(user_id, client_id)` also covers two requests in flight.
2. **Geofence** - `ST_Covers` against the ward polygons. A point outside every ward
   is refused with **422** and a bilingual body:
   `{"code": "outside_service_area", "message": {"en": ..., "kn": ...}}`.
   Nothing is written and no image is resized.
3. **Photos** - 1 to 3 files, 8 MB each before processing, JPEG/PNG/WebP. Each is
   scaled to 1600 px on the long edge and re-encoded as JPEG quality 82, which
   drops all EXIF. The GPS coordinate read from the original EXIF is kept in
   `complaints.photo_meta`, never in the stored object.
4. **Duplicates** - same category within 30 m and 14 days is not a new ticket: the
   row is stored with `status = duplicate` and `duplicate_of`, and the original's
   `affected_count` goes up. Every duplicate also gets an append-only
   `duplicate_linked` event on the original.
5. **Upload** - objects go to `complaints/<id>/photo/<n>.jpg` and
   `complaints/<id>/voice.<ext>`; keys contain no citizen data.
6. **Audit** - a `created` event (category, ward, photo count, duplicate link) is
   appended before the commit.
7. **AI job** - queued on Celery's `analysis` queue after the commit, so a broker
   outage cannot lose the complaint. A duplicate never queues a job.

Reads sign photo URLs, so a `photo_urls` entry is a short-lived GET URL rather than
an object key. Signing uses `S3_PUBLIC_ENDPOINT_URL` when set, because a SigV4
signature covers the host: compose signs for `http://minio:9000` internally and for
`http://localhost:9000` when handing URLs to a phone.

Run the worker (it is part of `docker compose up`):

```bash
docker compose logs -f worker          # "Task app.worker.tasks.analyze_complaint received"
```

## Complaint letter (chunk 4)

`app/complaint_text` writes the formal complaint that actually reaches a
department, in Kannada and in English, from facts that are already resolved.

| Module | What it owns |
| --- | --- |
| `facts.py` | `ComplaintFacts`: the frozen values a letter states, and the only place that decides how a coordinate (5 decimals), the Google Maps link, the IST report date and the ward line are written |
| `glossary.py` | One Kannada word per concept (pothole, garbage, drain, ward, severity, plus the four severity labels), each with a `reviewed` flag |
| `routing.py` | Category to department: pothole to Roads, garbage to Health and Sanitation, drainage to Drainage/UGD. Reads `departments`; falls back to a mirror of migration `0003` so a letter can be built without a session |
| `templates.py` | One shared bilingual letter skeleton plus one problem clause per category |
| `polish.py` | Optional, feature-flagged LLM rewrite and its client |
| `validator.py` | Proof that a rewrite kept every fact |
| `render.py` | `render_letter()`: template first, polished text only when it validates |

```python
from app.complaint_text import (
    render_letter,
    polisher_from_settings,
    department_contact_for_category,
)

facts = ComplaintFacts(
    complaint_id=complaint.id,
    category=complaint.category,
    severity=complaint.severity,
    severity_score=complaint.ai_score,
    latitude=latitude,
    longitude=longitude,
    ward_number=ward.ward_number,
    ward_code=ward.code,
    ward_name_en=ward.name_en,
    ward_name_kn=ward.name_kn,
    department=department_contact_for_category(session, complaint.category),
    reported_at=complaint.created_at,
    description=complaint.text_note,
)
letter = render_letter(facts, polisher_from_settings(settings))
letter.subject.kn, letter.body.kn  # and the English pair
```

A letter states the complaint number, the ward in both languages, the coordinates to
five decimals, a Google Maps link, the severity label and score, the report date and
the citizen's own description, addressed to the department that owns the category.

### The polish step is optional and cannot change facts

`LLM_POLISH_ENABLED=false` (the default) means the templates are sent as written and
no request leaves the API. When enabled, each language's body is rewritten and then
checked against the original facts: the complaint id, both coordinates, the map link,
the score and that language's severity label must all survive, and no five-decimal
number other than the complaint's two coordinates may appear. One failure rejects
that language's rewrite, records why in `ComplaintLetter.fallback_reasons`, and sends
the template instead. `ComplaintLetter.template_body` always holds the deterministic
version, so a dispatch record can show exactly what an officer approved.

Snapshots live in `tests/snapshots/complaint_text/` (3 categories x 4 severities x 2
languages). Regenerate deliberately and read the diff:

```bash
UPDATE_SNAPSHOTS=1 pytest tests/test_complaint_text_snapshots.py
```

### Kannada review

Every Kannada string is a draft until a native speaker at the Corporation signs it
off. Each glossary term carries `reviewed=False`, `TODO(kn-review)` sits on every
Kannada line in `glossary.py` and on both Kannada builders in `templates.py`, and
`unreviewed_terms()` lists exactly what is outstanding.
`tests/test_complaint_text_kannada.py` fails if a marker or flag is dropped, so the
outstanding review cannot be forgotten in a later chunk.

## AI analysis (chunk 5)

The Celery task `app.worker.tasks.analyze_complaint` is the AI pass. It reads the
complaint's photos from object storage (the AI service needs no storage access),
sends them to `services/ai`'s `POST /analyze` together with the context, and stores
the verdict.

What the task collects as context:

| Feature | Source |
| --- | --- |
| `duplicate_count` | complaints pointing at this one through `duplicate_of` |
| `age_days` | `created_at` to now |
| `near_school_m`, `near_hospital_m`, `near_market_m` | `pois`, via `ST_DWithin` + `ST_Distance` (300 m search radius) |
| `road_class` | not available yet - sent as unknown, which earns no points |

What it writes:

- `category` - the detected category, except when the model answered `other` (a
  citizen's choice is not replaced with "unknown");
- `ai_score`, `ai_severity`, `ai_reason` - the queryable summary;
- `severity` - only while no officer has set it; an override is never overwritten;
- `ai_analysis` (JSONB) - the full verdict for retraining: model version,
  confidence, cues, reason codes (English and Kannada), context, photo keys;
- one append-only event: `ai_analyzed`, or `ai_fallback`;
- `status` - `submitted` to `ai_verified` only when the category matched; a
  mismatch stays `submitted` for a human.

Retry and fallback:

- timeout, connection error or 5xx: retried 3 times with 30/60/90 s backoff;
- when the attempts are spent, or on a 4xx or an unreadable photo: stored as
  **medium** (`ai_score = 50`), `ai_reason` states manual review is needed, and the
  complaint stays in the queue. No complaint is ever left without a severity;
- the AI service is never called for a duplicate or a rejected report.

`AI_INTERNAL_TOKEN` is sent as `X-Internal-Token` when set; leave it empty in
development, where the AI service does not check it.

Load the facility list severity uses:

```bash
make pois                                   # bash scripts/dev.sh pois
```

The file is `infra/data/davanagere_pois.geojson` (mounted at `/data`); see
`infra/data/README.md` for what a real list must contain.

Migration `0006_ai_analysis` adds `pois`, `complaints.ai_analysis` and the two new
event types.

## Tests

```bash
pytest -q
ruff check . && ruff format --check . && mypy
```

Schema tests need PostgreSQL. They create `<database>_test`, run
`alembic upgrade head` against it once, and roll back every test, so your
development data is untouched. Point `DATABASE_URL` at a server, for example:

```bash
DATABASE_URL=postgresql+psycopg://civic:civic_local_dev@localhost:5433/civic_nexus pytest -q
```

Without a reachable server those tests skip with an explicit reason; the rest of
the suite (health, migration chain, GeoJSON parsing) still runs.

Run locally:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv/Scripts/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

Or through the stack from the repository root: `make up`.
