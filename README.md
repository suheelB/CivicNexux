# Civic Nexus

Mobile-first civic complaint platform for **Davanagere city only** (Davanagere City
Corporation, 45 wards, Karnataka, India).

Citizens photograph a problem, the app captures GPS coordinates, the AI service
verifies the category and scores severity, and the system writes a formal
complaint in **Kannada and English** for the correct authority. Authorities work
the case in the admin dashboard; citizens get status notifications.

## Repository layout

```
apps/mobile      Flutter app (Android first), Riverpod, en + kn localisation
apps/admin       React + TypeScript + Vite authority dashboard
services/api     FastAPI core API (PostgreSQL + PostGIS, Redis, MinIO)
services/ai      FastAPI AI microservice (ONNX vision, LLM text polish)
infra            Infrastructure helpers for dev and CI
docs             Architecture and decisions
```

## Prerequisites

- Docker with Compose v2 (`docker compose version`)
- Flutter for `apps/mobile`. The exact version and the Material import path are stated
  once, in [Flutter toolchain](#flutter-toolchain).
- Python 3.12+ and Node 20+ only when running tests outside Docker
- GNU Make, or the bundled `scripts/dev.sh` (same commands, no make needed). On
  Windows, run everything from Git Bash.
- Python 3.12 is what CI and the containers use; newer 3.x works for local tests.

## Flutter toolchain

**The single place that states the Flutter version and the Material import path.** CI,
the local SDK and the code comments all point here.

| Item | Value |
| --- | --- |
| SDK | **Flutter 3.50.1** / Dart 3.14.0 (pinned as `flutter-version` in `.github/workflows/ci.yml`; the local SDK in `tools/flutter` must match) |
| Material widgets | `package:material_ui/material_ui.dart` |
| Cupertino localisations | `package:cupertino_ui/cupertino_ui.dart` |
| Not used | `package:flutter/material.dart` (deprecated since Flutter 3.47) |

Flutter 3.47 moved the Material widgets out of `package:flutter/material.dart` into the
first-party `material_ui` package and deprecated the old library. The app therefore
depends on `material_ui` and `cupertino_ui`; both are official Flutter packages and both
ship Kannada.

Widgets and localisations must come from the same library, so
`apps/mobile/lib/app.dart` registers `material_ui`/`cupertino_ui`'s
`GlobalMaterialLocalizations` and `GlobalCupertinoLocalizations` next to the generated
delegates. Without them a non-English locale has no `MaterialLocalizations` and the
first widget throws; English alone hides that behind `MaterialApp`'s built-in fallback.
The generated `lib/l10n/app_localizations*.dart` still imports the deprecated
`flutter_localizations` classes, so `apps/mobile/analysis_options.yaml` excludes it from
`flutter analyze` (it is regenerated on every `pub get` and never committed).

**Rejected alternative:** pinning the last SDK before the split, Flutter 3.44.9. It would
keep `package:flutter/material.dart` and the original dependency list, but 3.44 is the
end of its patch line, sits six minor releases behind, and the geolocation, camera,
drift and FCM plugins this project adds next routinely raise their Flutter minimum to
3.47+. Pinning would freeze the dependency set and forfeit engine fixes. Reverting is
still a single change (drop `material_ui`/`cupertino_ui`, restore the old imports and
delegates) if that trade-off is ever preferred.

Changing the pin means changing all three in one commit: this table, `flutter-version`
in `.github/workflows/ci.yml`, and the SDK in `tools/flutter`.

## Quick start

```bash
cp .env.example .env     # or: make env
make up                  # build + start postgres, redis, minio, api, ai-service, admin
```

No GNU Make? `bash scripts/dev.sh up` runs the same steps (`bash scripts/dev.sh help`
lists every command).

| Service         | URL                          | Port variable        |
| --------------- | ---------------------------- | -------------------- |
| API             | http://localhost:8000/health | `API_PORT`           |
| API docs        | http://localhost:8000/docs   |                      |
| AI service      | http://localhost:8100/health | `AI_PORT`            |
| AI docs         | http://localhost:8100/docs   |                      |
| Admin dashboard | http://localhost:5173        | `ADMIN_PORT`         |
| MinIO console   | http://localhost:9001        | `MINIO_CONSOLE_PORT` |
| MinIO S3 API    | http://localhost:9000        | `MINIO_PORT`         |
| PostgreSQL      | localhost:5432               | `POSTGRES_PORT`      |
| Redis           | localhost:6379               | `REDIS_PORT`         |

`make down` stops the stack, `make logs` follows the logs.

Every published port comes from a variable in `.env`, so a host port clash (another
project's Postgres on 5432, for example) is a one-line fix:

```bash
make ports                          # or: bash scripts/dev.sh ports
POSTGRES_PORT=5433                  # edit .env, then restart
ADMIN_PORT=5174
```

Container-to-container traffic uses the service names and internal ports, so only the
published ports change. `make doctor` checks the tools and reports every configured
port in one pass.

The MinIO service uses the archived `bitnamilegacy/minio` image because MinIO stopped
publishing anonymous pulls in 2025; the bundled server is the same MinIO binary and the
S3 API is unchanged. Set `MINIO_IMAGE=` in `.env` to use another image (production needs
a licensed official build); the ports and environment variables stay the same.

## Commands

```bash
make help          # list every target
make doctor        # check local tools and every host port the stack needs
make up            # start the dev stack and wait for both /health endpoints
make down          # stop the stack (volumes are kept)
make test          # pytest (api, ai), Vitest (admin), flutter test (mobile)
make lint          # ruff + mypy, eslint + tsc, flutter analyze
make migrate       # alembic upgrade head (PostGIS extension + schema + departments)
make wards         # load ward polygons from infra/data/davanagere_wards.geojson
make pois          # load schools/hospitals/markets from infra/data/davanagere_pois.geojson
make staff m="--email x@y --role super_admin --password-stdin"   # create a staff login
make migration m="add complaint tables"
make setup         # local venvs, npm ci, flutter pub get + gen-l10n
make ci            # run every GitHub workflow step locally
```

`scripts/dev.sh` mirrors every target, so a machine without GNU Make still has the full
set: `bash scripts/dev.sh test`, `... ci`, `... help`. When Flutter is not on `PATH`,
the Makefile and `scripts/dev.sh` use `tools/flutter` automatically; point them elsewhere
with `make lint-mobile FLUTTER=/path/to/flutter`.
PostGIS is created by migration `0001_enable_postgis`, so a fresh database needs nothing
beyond `make migrate`.

Mobile needs the native shells generated once (they are not committed):

```bash
make mobile-platform   # flutter create --platforms=android,ios --org in.civicnexus .
cd apps/mobile && flutter run
```

`tools/flutter` is an optional local Flutter SDK (git-ignored, as is the older
`.tools/flutter`); both `scripts/dev.sh` and the Makefile use it automatically when
`flutter` is not on `PATH`. It must be the pinned version from
[Flutter toolchain](#flutter-toolchain).

To run the app on a USB-connected phone, `bash scripts/run-phone.sh [serial]` waits for
the device, builds the debug APK, installs it and launches the app.

The mobile SDK version and Material imports are stated once, in
[Flutter toolchain](#flutter-toolchain).

## Language policy

Kannada is a first-class language. Every user-facing string lives in a
localisation file (`apps/mobile/lib/l10n/*.arb`, `apps/admin/src/i18n/messages.ts`)
and exists in both `en` and `kn`. Unreviewed Kannada is marked
`TODO(kn-review)`; see [apps/mobile/lib/l10n/TODO-kn-review.md](apps/mobile/lib/l10n/TODO-kn-review.md).

## Privacy

- Phone numbers are hashed with a pepper (`PHONE_HASH_PEPPER`), never stored or logged in clear text.
- EXIF is stripped except GPS coordinates.
- No PII in logs.
- Consent screen and a data-deletion endpoint are required (later chunks), per India's DPDP Act.

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) - components, data flow, complaint lifecycle.
- [docs/ML_PLAN.md](docs/ML_PLAN.md) - vision model data, labelling guide, evaluation
  metrics and the quarterly retrain loop.
