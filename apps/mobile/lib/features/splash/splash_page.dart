import 'package:civic_nexus/core/bootstrap/splash_providers.dart';
import 'package:civic_nexus/design/aurora.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// First screen: the civic signal fades in while local state is read, then the
/// router sends the citizen to language, consent, login or home.
class SplashPage extends ConsumerStatefulWidget {
  const SplashPage({super.key});

  @override
  ConsumerState<SplashPage> createState() => _SplashPageState();
}

class _SplashPageState extends ConsumerState<SplashPage> {
  @override
  void initState() {
    super.initState();
    Future<void>(() async {
      await Future<void>.delayed(ref.read(splashDelayProvider));
      if (!mounted) {
        return;
      }
      ref.read(splashDoneProvider.notifier).finish();
    });
  }

  @override
  Widget build(BuildContext context) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final CivicColors colors = CivicThemeColors.of(context);

    return Scaffold(
      body: AuroraBackground(
        child: SafeArea(
          child: Padding(
            padding: const EdgeInsets.all(CivicSpace.xl),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                const Spacer(flex: 3),
                const CivicBrandMark(size: 84, glow: true),
                const SizedBox(height: CivicSpace.xl),
                MediaQuery.withClampedTextScaling(
                  maxScaleFactor: 1.4,
                  child: Text(
                    l10n.appName,
                    style: const TextStyle(
                      fontFamily: 'CivicSans',
                      fontFamilyFallback: <String>['CivicSansKn'],
                      fontSize: 42,
                      height: 1.1,
                      fontWeight: FontWeight.w700,
                      letterSpacing: -1.4,
                    ).copyWith(color: colors.textPrimary),
                  ),
                ),
                const SizedBox(height: CivicSpace.s),
                Text(
                  l10n.tagline,
                  style: TextStyle(
                    fontFamily: 'CivicSans',
                    fontFamilyFallback: const <String>['CivicSansKn'],
                    fontSize: 16,
                    height: 1.5,
                    color: colors.textSecondary,
                  ),
                ),
                const Spacer(flex: 4),
                Row(
                  children: <Widget>[
                    const CivicStepDots(count: 3, active: 0),
                    const Spacer(),
                    Text(
                      'DVG',
                      style: TextStyle(
                        fontFamily: 'CivicMono',
                        fontSize: 12,
                        letterSpacing: 2,
                        color: colors.textSecondary,
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
