import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Whether the splash screen has finished its minimum display time.
class SplashDone extends Notifier<bool> {
  @override
  bool build() => false;

  /// Leave the splash screen.
  void finish() => state = true;
}

/// Splash gate read by the router.
final NotifierProvider<SplashDone, bool> splashDoneProvider =
    NotifierProvider<SplashDone, bool>(SplashDone.new);

/// Minimum splash time; tests override it with [Duration.zero].
final Provider<Duration> splashDelayProvider = Provider<Duration>(
  (Ref ref) => const Duration(milliseconds: 900),
);
