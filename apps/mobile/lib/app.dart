import 'package:civic_nexus/core/community/deep_link.dart';
import 'package:civic_nexus/core/locale/locale_controller.dart';
import 'package:civic_nexus/core/router/app_router.dart';
import 'package:civic_nexus/design/motion.dart';
import 'package:civic_nexus/design/theme.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:cupertino_ui/cupertino_ui.dart' show GlobalCupertinoLocalizations;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

/// Root widget: wires localisation delegates, the active locale, the theme and
/// the router.
///
/// The Flutter version and the Material import path are stated in one place: the
/// "Flutter toolchain" section of the README.
class CivicNexusApp extends ConsumerWidget {
  const CivicNexusApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final Locale locale = ref.watch(localeControllerProvider);
    final GoRouter router = ref.watch(appRouterProvider);
    final ThemeMode themeMode = ref.watch(appThemeProvider);
    final bool reduceMotion = ref.watch(reduceMotionProvider);
    final bool liteEffects = ref.watch(liteEffectsProvider);

    // A push notification (or a row in the update inbox) sets a path here; the
    // router opens it and the slot is cleared so the screen does not reopen.
    ref.listen<String?>(pendingDeepLinkProvider, (String? _, String? link) {
      if (link == null) {
        return;
      }
      ref.read(pendingDeepLinkProvider.notifier).state = null;
      router.push(link);
    });

    return MaterialApp.router(
      routerConfig: router,
      onGenerateTitle: (BuildContext context) =>
          AppLocalizations.of(context).appName,
      debugShowCheckedModeBanner: false,
      // Both palettes are first class; the default follows the phone.
      theme: buildCivicTheme(CivicColors.light),
      darkTheme: buildCivicTheme(CivicColors.dark),
      themeMode: themeMode,
      locale: locale,
      // The OS "remove animations" setting and the in-app switch both win over
      // any component's animation; "lite effects" additionally drops blur.
      builder: (BuildContext context, Widget? child) {
        final bool osReduced = MediaQuery.disableAnimationsOf(context);
        return CivicMotionScope(
          data: CivicMotionData(animate: !osReduced && !reduceMotion),
          child: CivicEffectsScope(
            lite: liteEffects || osReduced,
            child: child ?? const SizedBox.shrink(),
          ),
        );
      },
      supportedLocales: AppLocalizations.supportedLocales,
      // AppLocalizations.localizationsDelegates only carries the deprecated
      // flutter_localizations delegates. The widgets come from material_ui and
      // cupertino_ui, so their global delegates must be registered as well - or a
      // non-English locale finds no MaterialLocalizations and the first widget
      // throws (English would hide it via MaterialApp's built-in fallback).
      localizationsDelegates: <LocalizationsDelegate<dynamic>>[
        ...AppLocalizations.localizationsDelegates,
        GlobalMaterialLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
    );
  }
}
