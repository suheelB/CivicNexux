import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// App-wide key/value store.
///
/// `main()` loads the instance and overrides this provider; tests override it
/// with `SharedPreferences.setMockInitialValues`. There is deliberately no
/// default, so a missing override fails loudly instead of losing writes.
final Provider<SharedPreferences> sharedPreferencesProvider =
    Provider<SharedPreferences>(
      (Ref ref) => throw UnimplementedError(
        'sharedPreferencesProvider must be overridden in main() and in tests',
      ),
    );
