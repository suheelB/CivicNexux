import 'package:civic_nexus/core/storage/preferences.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Holds the active UI locale and remembers it across launches.
///
/// English is the initial locale; Kannada is a first-class alternative. The
/// supported set comes from the generated [AppLocalizations.supportedLocales], so
/// adding an ARB file is the only step needed to offer another language later.
class LocaleController extends Notifier<Locale> {
  static const String _key = 'locale_code';

  @override
  Locale build() {
    final String? code = ref
        .read(sharedPreferencesProvider)
        .getString(_key);
    for (final Locale locale in AppLocalizations.supportedLocales) {
      if (locale.languageCode == code) {
        return locale;
      }
    }
    return const Locale('en');
  }

  /// Switch to [locale] when it is supported; otherwise keep the current one.
  Future<void> setLocale(Locale locale) async {
    if (!AppLocalizations.supportedLocales.contains(locale)) {
      return;
    }
    state = locale;
    final SharedPreferences prefs = ref.read(sharedPreferencesProvider);
    await prefs.setString(_key, locale.languageCode);
  }

  /// Flip between English and Kannada.
  Future<void> toggle() {
    return setLocale(
      state.languageCode == 'en' ? const Locale('kn') : const Locale('en'),
    );
  }
}

/// Active locale for the whole app.
final NotifierProvider<LocaleController, Locale> localeControllerProvider =
    NotifierProvider<LocaleController, Locale>(LocaleController.new);
