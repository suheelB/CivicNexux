# Civic Nexus mobile (`apps/mobile`)

Flutter app, Android first. Riverpod for state, go_router for navigation, Dio for
HTTP, `shared_preferences` for the small amount of persisted state (locale,
onboarding, tokens).

## Screens (chunk 8)

| Route            | Screen                                                    |
| ---------------- | --------------------------------------------------------- |
| `/splash`        | Brand while local state loads                             |
| `/language`      | Language picker, Kannada first                            |
| `/consent`       | DPDP notice; accept is disabled until the checkbox is on  |
| `/login`         | Phone number, then `POST /auth/otp/request`               |
| `/otp`           | 6-digit code, then `POST /auth/otp/verify`                |
| `/home`          | "Report a problem" button and the three category shortcuts |
| `/settings`      | Language, sign out, delete my data, versions              |

`lib/core/router/app_router.dart` owns the order: splash -> language -> consent ->
login -> home. Completing a gate moves the app on by itself; no screen pushes the
next route except settings and "change number".

## Report flow (chunk 9)

`/report` is category grid -> camera -> confirm -> sent, one page with four steps
(`lib/features/report/`).

- **Category**: six icons (pothole, damaged road, garbage, drainage, water logging,
  other). Picking one starts the GPS fix and opens the camera.
- **Camera**: `image_picker` with `maxWidth/maxHeight: 1600` and `imageQuality: 82`,
  so the JPEG leaves the phone already compressed. 1-3 photos; extras are added
  from the confirm step.
- **Confirm**: OpenStreetMap via `flutter_map`, pin fixed at the centre (drag the
  map to move it), accuracy chip (green <=20 m, amber <=50 m, red beyond), optional
  text note with on-device dictation (`speech_to_text`, `kn-IN`/`en-IN`, falls back
  to typing), then send.
- **Sent**: complaint number, plus the AI verdict as soon as
  `GET /complaints/{id}` reports one (the API analyses asynchronously).

### Offline queue

A transient failure (`network`, `timeout`) stores the report in a drift table
(`QueuedReports`) and shows "saved on this phone". Photos are copied into the app
support directory so the OS cache cannot clear them. The home screen shows a
banner with the count and a "Send now" button; the queue also retries on its own
with 60 s, 120 s, 240 s ... backoff capped at an hour. Retries reuse the stored
`client_id`, so a duplicate send cannot create a second complaint. A report the
API refuses (`outside_service_area`, validation, auth) stays queued but is not
retried automatically.

### Geofence

The API's PostGIS ward polygons remain authoritative. The app only pre-checks a
coarse Davanagere box (`isInsideDavanagere`) to block an obviously out-of-city
photo, and shows the localized message when the API answers
`outside_service_area`.

### Permissions

`AndroidManifest.xml` declares INTERNET, FINE/COARSE location, CAMERA and
RECORD_AUDIO (dictation), plus a `RecognitionService` query. Camera denial, GPS
off, permission refusal and a failed fix each have their own localized message
and retry button.

### Tests

Widget tests fake the camera, location, speech, photo store and API, and turn map
tiles off (`mapTilesEnabledProvider`) because widget tests have no network. The
drift store itself is not exercised by `flutter test` (no sqlite3 on the Windows
test host); the queue logic is tested through the in-memory store.

## Tracking and community (chunk 10)

| Route              | Screen                                                        |
| ------------------ | ------------------------------------------------------------- |
| `/complaints`      | "My complaints", newest first, status and affected count       |
| `/complaints/:id`  | status, before/after photos and the timeline from the API       |
| `/nearby`          | open issues within 1 km on a map, with "I have this problem too" |
| `/wards`           | public ward report card: open/resolved counts, average fix time |
| `/updates`         | notification inbox; a row opens the complaint it is about       |

The timeline is drawn straight from `GET /complaints/{id}/timeline`, in the order
the API returns it, so the app cannot show a step the audit does not hold. Reopen
is offered only on a `resolved` complaint and requires a reason (3-500 characters),
which the API stores in the status event.

Upvotes are rate limited by the API; the screen shows the API's own message for a
429 rather than inventing a second limit on the phone.

### Deep links

`lib/core/community/deep_link.dart` parses the three forms a notification can
carry — `civicnexus://complaint/42`, `https://civicnexus.in/complaint/42` and
`/complaints/42`, plus the FCM data payload — into the detail route. The manifest
declares matching intent filters, and a link lands in `pendingDeepLinkProvider`,
which the root widget pushes and clears. The update inbox uses the same path, so
there is one navigation code path to test.

Not wired yet: the app has no FCM SDK or `google-services.json`, so a notification
*delivered by a push provider* cannot reach the process; the payload parser and the
route it resolves to are in place for when that dependency is added.

## Requirements

- Flutter **3.32 or newer** (generated localisations live in `lib/l10n`; the old
  synthetic `flutter_gen` package was removed).
- Android SDK for running on a device or emulator.

## Native shells

The Android/iOS project folders are generated, not committed, because they are
toolchain-specific. Create them once (this does not touch `lib/` or `test/`):

```bash
cd apps/mobile
flutter create --platforms=android,ios --org in.civicnexus .
flutter pub get
flutter run
```

The root `make mobile-platform` runs the same command.

## API configuration

The base URL is compile-time configuration (`--dart-define`), never a secret:

| Define             | Default                 | Notes                                              |
| ------------------ | ----------------------- | -------------------------------------------------- |
| `API_BASE_URL`     | `http://10.0.2.2:8000`  | Android emulator's name for the host machine        |
| `CONSENT_VERSION`  | `2026-12-dpdp-v1`       | Must equal the API's `CONSENT_VERSION`              |
| `APP_VERSION`      | `0.1.0`                 | Shown in Settings                                   |

Emulator against the dev stack:

```bash
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

Physical phone on the same Wi-Fi (find the host IP with `ipconfig`):

```bash
flutter run --dart-define=API_BASE_URL=http://192.168.1.20:8000
```

The dev API's OTP provider is `console`: the code is printed in `make logs`, not
sent by SMS.

## Networking behaviour

`lib/core/network/dio_provider.dart` attaches `Authorization: Bearer ...` to every
request. A 401 triggers exactly one refresh (`POST /auth/refresh`); concurrent
failures share that single call. If the refresh is rejected the session is
cleared and the router returns to `/login`. Server errors arrive as
`{"detail": {"code": "otp_invalid"}}`; `lib/core/network/api_exception.dart` maps
those codes, plus transport failures, to `en`/`kn` messages — no English server
text is ever shown.

## Localisation

- Source of truth: `lib/l10n/app_en.arb` and `lib/l10n/app_kn.arb`.
- `flutter pub get` / `flutter gen-l10n` generate `AppLocalizations` into
  `lib/l10n` (git-ignored).
- Every string must exist in both languages; unreviewed Kannada is tracked in
  `lib/l10n/TODO-kn-review.md`.
- The language choice is stored by `LocaleController` and applies on the next
  frame, so no restart is needed.

## Checks

```bash
flutter pub get
flutter gen-l10n
flutter analyze
flutter test
```
