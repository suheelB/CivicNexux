# Civic Nexus mobile (`apps/mobile`)

Flutter app, Android first. Chunk 0 shows the product name and a working English /
Kannada switch; complaint capture, GPS, offline queue and notifications arrive in
later chunks.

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

## Localisation

- Source of truth: `lib/l10n/app_en.arb` and `lib/l10n/app_kn.arb`.
- `flutter pub get` / `flutter gen-l10n` generate `AppLocalizations` into
  `lib/l10n` (git-ignored).
- Every string must exist in both languages; unreviewed Kannada is tracked in
  `lib/l10n/TODO-kn-review.md`.

## Checks

```bash
flutter pub get
flutter gen-l10n
flutter analyze
flutter test
```
