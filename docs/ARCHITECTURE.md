# Civic Nexus - Architecture

Status: **chunk 0**. This document describes the target architecture and marks what
exists today. Anything labelled *planned* is not implemented yet; do not treat it as
available behaviour.

## 1. Scope

Civic Nexus serves **Davanagere city only**. The service area is the 45 wards of
Davanagere City Corporation (DCC), Karnataka. A complaint whose coordinates fall
outside every ward polygon is rejected; there is no "other city" fallback and no
manual bypass for citizens.

## 2. System context

```mermaid
flowchart LR
  citizen["Citizen (Flutter, Android)"] -->|"HTTPS + JWT"| api["API service<br/>FastAPI"]
  admin["Authority (React admin)"] -->|"HTTPS + JWT"| api
  api -->|"HTTP (internal)"| ai["AI service<br/>FastAPI + ONNX"]
  api --> pg[("PostgreSQL 16<br/>+ PostGIS")]
  api --> redis[("Redis<br/>cache + Celery")]
  api --> minio[("MinIO<br/>complaint photos")]
  api -->|"FCM"| fcm["Firebase Cloud Messaging"]
  worker["Celery worker<br/>analysis queue"] --> pg
  worker --> redis
  worker -->|"HTTP (internal)"| ai
  api -.->|"polish text only"| llm["LLM API (optional)"]
  ai -.-> llm
  admin -->|"MapLibre + OSM tiles"| tiles["OpenStreetMap tiles"]
```

Today the Compose stack runs `postgres` (PostGIS 16), `redis`, `minio`, `api`,
`worker`, `ai-service` and `admin`. Notifications and map layers arrive in later
chunks.

## 3. Components

| Component | Path | Responsibility |
| --- | --- | --- |
| Mobile app | `apps/mobile` | Capture photo + GPS, offline queue, complaint status, en/kn UI |
| Admin dashboard | `apps/admin` | Review complaints, override severity, status changes, ward map |
| API | `services/api` | Auth, complaints, wards/geofence, media, audit events, notifications |
| AI service | `services/ai` | Category verification, severity 0-100 + band + reason, bilingual text |
| Infra | `infra`, `docker-compose.yml` | Local stack, CI helpers, deployment notes |

The AI service is internal-only. It is reachable from the API over the Compose
network and is never exposed to the public internet in production.

## 4. Complaint lifecycle

```mermaid
sequenceDiagram
  autonumber
  participant C as Citizen app
  participant API as API
  participant AI as AI service
  participant DB as PostGIS
  participant A as Authority (admin)
  participant N as Notification
  participant M as MinIO
  participant R as Redis (queue)
  participant W as Celery worker

  C->>API: POST /complaints (1-3 photos, lat/lon, category, client_id)
  API->>DB: idempotency - seen (user_id, client_id)?
  API->>DB: ward lookup, ST_Covers(point)
  alt outside Davanagere wards
    API-->>C: 422 outside_service_area (en + kn), nothing written
  else inside a ward
    API->>API: resize to 1600 px, re-encode JPEG (EXIF dropped, GPS kept in DB)
    API->>DB: same category within 30 m / 14 days?
    alt duplicate found
      API->>DB: duplicate row + affected_count + 1 + duplicate_linked event
      API-->>C: 201, status duplicate (no AI job)
    else new problem
      API->>M: upload photos + voice note
      API->>DB: insert complaint + append event (created)
      API->>R: enqueue analyze_complaint
      API-->>C: 201, status submitted
    end
  end
  R->>W: analyze_complaint(complaint_id)
  W->>AI: POST /analyze
  A->>API: PATCH /complaints/{id}/status (acknowledge / in_progress / closed)
  API->>DB: append event (status_changed, actor, before/after)
  API->>N: notify citizen
```

State changes are append-only: the `complaints` row keeps the current status for
fast reads, while `events` is the immutable history. Severity overrides by an admin
write both the new value on the complaint and an event row with the original AI
value, which is the retraining signal.

## 5. Geofence

- Ward polygons are stored in PostGIS (`wards.geom`, SRID 4326) with ward number 1-45.
- A complaint point is accepted only if some ward polygon contains it:
  `ST_Contains(wards.geom, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326))`.
- The check runs server-side on every submission. The mobile app also warns early,
  but the server is authoritative.
- Ward boundary data is seeded from an authoritative DCC source and versioned; the
  edition used to validate a complaint is recorded with it.

## 6. AI as decision support

The vision model returns a category, a severity score (0-100), a band
(Low/Medium/High/Critical) and a one-line reason. This is a suggestion:

- Admins may override category and severity; the override is stored with the
  original prediction for retraining.
- Complaint text comes from deterministic templates in Kannada and English. An LLM
  may polish wording when configured, but templates remain the fallback and every
  fact (category, ward, coordinates, severity, map link) is inserted by code, never
  generated.

## 7. Data and storage

- **PostgreSQL + PostGIS**: complaints, wards, users/roles, `events` (append-only audit).
- **Redis**: caching, Celery broker and result backend.
- **MinIO**: original and "after" photos. Objects are private; downloads are
  short-lived presigned URLs.
- **Postgres volumes** are named (`pgdata`), so `make down` keeps data.

Schema migrations run through Alembic from `services/api/migrations`. Chunk 0 ships one
migration, `0001_enable_postgis`, which enables the PostGIS extension so `make migrate`
produces the full baseline on an empty database; later chunks add the schema itself.

## 8. Privacy (DPDP Act)

- Consent is captured explicitly before the first submission and stored with a
  timestamp and version.
- Phone numbers are hashed with a server-side pepper; the clear number is never
  stored, returned or logged.
- EXIF is stripped from uploaded photos except GPS (needed for the complaint).
- Logs contain identifiers (complaint id, request id), never PII.
- A data-deletion endpoint erases or anonymises a citizen's data while keeping
  legally required audit rows.

## 9. Localisation

- Kannada and English are equal citizens: every string exists in both.
- Mobile: ARB files in `apps/mobile/lib/l10n`, type-safe `AppLocalizations`.
- Admin: typed message catalogs in `apps/admin/src/i18n`.
- Backend complaint text: bilingual templates with `TODO(kn-review)` on strings that
  still need a native speaker's review.

## 10. Local development and CI

```mermaid
flowchart TB
  dev["Developer"] --> compose["docker compose up"]
  compose --> pg[PostGIS]
  compose --> redis[Redis]
  compose --> minio[MinIO]
  compose --> api["api :8000"]
  compose --> ai["ai :8100"]
  compose --> admin["admin :5173"]
  ci["GitHub Actions"] --> apiTests["pytest + ruff + mypy"]
  ci --> adminTests["eslint + tsc + vitest + build"]
  ci --> mobileTests["flutter analyze + test"]
  ci --> composeCheck["docker compose config"]
```

Ports are published to `127.0.0.1` only, so the stack is not exposed on the local
network. Each service has its own health check; `make up` waits for both `/health`
endpoints before returning.

The Flutter SDK pin and the Material import path for `apps/mobile` are recorded once, in
the README's [Flutter toolchain](../README.md#flutter-toolchain) section. CI's
`flutter-version` and the local `tools/flutter` SDK follow that section.

## 11. Decisions and non-goals

- **Monorepo**: one PR can change API, AI service, admin and mobile together; CI
  runs all four.
- **Simple over clever**: plain FastAPI routers, SQLAlchemy 2 typed models, plain
  ARB/i18n catalogs, no service mesh, no message bus beyond Celery/Redis.
- **Non-goals for now**: multi-city support, offline map tiles, in-app chat,
  payments, public complaint feed.
