import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Build-time configuration for the mobile app.
///
/// Everything here comes from `--dart-define`, so no secret or environment
/// specific URL is compiled in besides a local-dev default.
class AppConfig {
  const AppConfig({
    required this.apiBaseUrl,
    required this.consentVersion,
    required this.appVersion,
  });

  /// Core API root, without a trailing slash.
  final String apiBaseUrl;

  /// Consent text version the API expects; must match `CONSENT_VERSION` there.
  final String consentVersion;

  /// Shown in Settings.
  final String appVersion;

  /// Values baked in by `--dart-define`.
  ///
  /// `10.0.2.2` is the host machine as seen from the Android emulator. A phone
  /// on the same Wi-Fi needs `--dart-define=API_BASE_URL=http://<host-ip>:8000`.
  static const AppConfig fromEnvironment = AppConfig(
    apiBaseUrl: String.fromEnvironment(
      'API_BASE_URL',
      defaultValue: 'http://10.0.2.2:8000',
    ),
    consentVersion: String.fromEnvironment(
      'CONSENT_VERSION',
      defaultValue: '2026-12-dpdp-v1',
    ),
    appVersion: String.fromEnvironment('APP_VERSION', defaultValue: '0.1.0'),
  );
}

/// Active configuration; overridden in tests.
final Provider<AppConfig> appConfigProvider = Provider<AppConfig>(
  (Ref ref) => AppConfig.fromEnvironment,
);
