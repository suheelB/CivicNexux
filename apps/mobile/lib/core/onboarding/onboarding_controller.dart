import 'package:civic_nexus/core/config/app_config.dart';
import 'package:civic_nexus/core/storage/preferences.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// First-run progress: language picked, privacy notice accepted.
class OnboardingState {
  const OnboardingState({
    required this.languageChosen,
    required this.consented,
  });

  /// The citizen picked a language (or accepted the default).
  final bool languageChosen;

  /// The current consent text version was accepted.
  final bool consented;
}

/// Persists the two first-run gates so the router can decide where to send the
/// citizen on every launch.
class OnboardingController extends Notifier<OnboardingState> {
  static const String _languageKey = 'onboarding.language_chosen';
  static const String _consentKey = 'onboarding.consent_version';

  @override
  OnboardingState build() {
    final SharedPreferences prefs = ref.read(sharedPreferencesProvider);
    return OnboardingState(
      languageChosen: prefs.getBool(_languageKey) ?? false,
      consented:
          prefs.getString(_consentKey) ==
          ref.read(appConfigProvider).consentVersion,
    );
  }

  /// Remember that the language step is done (the locale itself is stored by
  /// the locale controller the moment the citizen taps an option).
  Future<void> finishLanguage() async {
    await ref
        .read(sharedPreferencesProvider)
        .setBool(_languageKey, true);
    state = OnboardingState(
      languageChosen: true,
      consented: state.consented,
    );
  }

  /// Record acceptance of the current consent version.
  Future<void> acceptConsent() async {
    await ref
        .read(sharedPreferencesProvider)
        .setString(_consentKey, ref.read(appConfigProvider).consentVersion);
    state = OnboardingState(languageChosen: state.languageChosen, consented: true);
  }
}

/// First-run state for the router.
final NotifierProvider<OnboardingController, OnboardingState>
onboardingControllerProvider =
    NotifierProvider<OnboardingController, OnboardingState>(
      OnboardingController.new,
    );
