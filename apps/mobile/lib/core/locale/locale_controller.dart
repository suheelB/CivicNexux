import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Holds the active UI locale.
///
/// English is the initial locale; Kannada is a first-class alternative. The
/// supported set comes from the generated [AppLocalizations.supportedLocales], so
/// adding an ARB file is the only step needed to offer another language later.
class LocaleController extends Notifier<Locale> {
  @override
  Locale build() => const Locale('en');

  /// Switch to [locale] when it is supported; otherwise keep the current one.
  void setLocale(Locale locale) {
    if (!AppLocalizations.supportedLocales.contains(locale)) {
      return;
    }
    state = locale;
  }

  /// Flip between English and Kannada.
  void toggle() {
    state = state.languageCode == 'en' ? const Locale('kn') : const Locale('en');
  }
}

/// Active locale for the whole app.
final NotifierProvider<LocaleController, Locale> localeControllerProvider =
    NotifierProvider<LocaleController, Locale>(LocaleController.new);
