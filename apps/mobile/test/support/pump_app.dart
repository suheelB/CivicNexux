import 'package:civic_nexus/app.dart';
import 'package:civic_nexus/core/bootstrap/splash_providers.dart';
import 'package:civic_nexus/core/reports/pending_report_store.dart';
import 'package:civic_nexus/core/reports/report_queue.dart';
import 'package:civic_nexus/core/storage/preferences.dart';
import 'package:civic_nexus/features/report/pin_map.dart';
import 'package:civic_nexus/features/report/report_flow_controller.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Consent version used by the default test configuration.
const String testConsentVersion = '2026-12-dpdp-v1';

/// Pump the real app with mocked preferences, an in-memory queue and no network.
///
/// [prefs] seeds persisted state (locale, onboarding, session). The splash delay
/// is zero so a test can `pumpAndSettle()` straight to its first screen.
Future<ProviderContainer> pumpApp(
  WidgetTester tester, {
  Map<String, Object> prefs = const <String, Object>{},
  List<Override> overrides = const <Override>[],
}) async {
  SharedPreferences.setMockInitialValues(prefs);
  final SharedPreferences instance = await SharedPreferences.getInstance();

  final ProviderContainer container = ProviderContainer(
    overrides: <Override>[
      sharedPreferencesProvider.overrideWithValue(instance),
      splashDelayProvider.overrideWithValue(Duration.zero),
      pendingReportStoreProvider.overrideWithValue(InMemoryPendingReportStore()),
      mapTilesEnabledProvider.overrideWithValue(false),
      aiSuggestionPollDelayProvider.overrideWithValue(Duration.zero),
      ...overrides,
    ],
  );
  addTearDown(container.dispose);

  await tester.pumpWidget(
    UncontrolledProviderScope(
      container: container,
      child: const CivicNexusApp(),
    ),
  );
  await tester.pumpAndSettle();
  return container;
}

/// Preferences for a citizen who finished onboarding and is signed in.
Map<String, Object> signedInPrefs({String locale = 'en'}) {
  return <String, Object>{
    'locale_code': locale,
    'onboarding.language_chosen': true,
    'onboarding.consent_version': testConsentVersion,
    'auth.access_token': 'test-access-token',
    'auth.refresh_token': 'test-refresh-token',
  };
}
