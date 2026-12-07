import 'package:civic_nexus/app.dart';
import 'package:civic_nexus/core/storage/preferences.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Loads persisted state (locale, onboarding, session) before the first frame,
/// then starts the app.
Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final SharedPreferences prefs = await SharedPreferences.getInstance();

  // ProviderScope owns every Riverpod provider; nothing else is global.
  runApp(
    ProviderScope(
      overrides: <Override>[
        sharedPreferencesProvider.overrideWithValue(prefs),
      ],
      child: const CivicNexusApp(),
    ),
  );
}
