import 'package:civic_nexus/core/locale/locale_controller.dart';
import 'package:civic_nexus/core/theme/app_theme.dart';
import 'package:civic_nexus/features/home/home_page.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:cupertino_ui/cupertino_ui.dart' show GlobalCupertinoLocalizations;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// Root widget: wires localisation delegates, the active locale and the theme.
///
/// The Flutter version and the Material import path are stated in one place: the
/// "Flutter toolchain" section of the README.
class CivicNexusApp extends ConsumerWidget {
  const CivicNexusApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final Locale locale = ref.watch(localeControllerProvider);

    return MaterialApp(
      onGenerateTitle: (BuildContext context) => AppLocalizations.of(context).appName,
      debugShowCheckedModeBanner: false,
      theme: buildAppTheme(),
      locale: locale,
      supportedLocales: AppLocalizations.supportedLocales,
      // AppLocalizations.localizationsDelegates only carries the deprecated
      // flutter_localizations delegates. The widgets come from material_ui and
      // cupertino_ui, so their global delegates must be registered as well - or a
      // non-English locale finds no MaterialLocalizations and the first widget
      // throws (English would hide it via MaterialApp's built-in fallback).
      localizationsDelegates: [
        ...AppLocalizations.localizationsDelegates,
        GlobalMaterialLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      home: const HomePage(),
    );
  }
}
