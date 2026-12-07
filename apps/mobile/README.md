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
