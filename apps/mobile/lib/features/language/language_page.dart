import 'package:civic_nexus/core/locale/locale_controller.dart';
import 'package:civic_nexus/core/onboarding/onboarding_controller.dart';
import 'package:civic_nexus/design/aurora.dart';
import 'package:civic_nexus/design/components/civic_button.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// Language picker, Kannada first. Tapping an option switches the whole UI at
/// once; Continue records that the step is done.
class LanguagePage extends ConsumerWidget {
  const LanguagePage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final Locale locale = ref.watch(localeControllerProvider);
    final CivicColors colors = CivicThemeColors.of(context);

    return Scaffold(
      body: AuroraBackground(
        child: SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(
              CivicSpace.xl,
              CivicSpace.l,
              CivicSpace.xl,
              CivicSpace.xl,
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Row(
                  children: <Widget>[
                    const CivicBrandMark(size: 36),
                    const Spacer(),
                    const CivicStepDots(count: 3, active: 0),
                  ],
                ),
                const SizedBox(height: CivicSpace.xxl),
                CivicHeadline(text: l10n.languageTitle),
                const SizedBox(height: CivicSpace.s),
                Text(
                  l10n.languageSubtitle,
                  style: TextStyle(
                    fontFamily: 'CivicSans',
                    fontFamilyFallback: const <String>['CivicSansKn'],
                    fontSize: 15,
                    height: 1.5,
                    color: colors.textSecondary,
                  ),
                ),
                const SizedBox(height: CivicSpace.xl),
                _LanguageOption(
                  code: 'kn',
                  label: l10n.languageNameKannada,
                  hint: l10n.kannada,
                  selected: locale.languageCode == 'kn',
                  onTap: () => ref
                      .read(localeControllerProvider.notifier)
                      .setLocale(const Locale('kn')),
                ),
                const SizedBox(height: CivicSpace.m),
                _LanguageOption(
                  code: 'en',
                  label: l10n.languageNameEnglish,
                  hint: l10n.english,
                  selected: locale.languageCode == 'en',
                  onTap: () => ref
                      .read(localeControllerProvider.notifier)
                      .setLocale(const Locale('en')),
                ),
                const Spacer(),
                CivicButton(
                  key: const Key('language_continue'),
                  label: l10n.continueLabel,
                  icon: CivicGlyph.chevron,
                  onPressed: () => ref
                      .read(onboardingControllerProvider.notifier)
                      .finishLanguage(),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// One large language card. The native name is the biggest text on the card, so
/// a reader finds their own script before anything else.
class _LanguageOption extends StatelessWidget {
  const _LanguageOption({
    required this.code,
    required this.label,
    required this.hint,
    required this.selected,
    required this.onTap,
  });

  final String code;
  final String label;
  final String hint;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);

    return Semantics(
      button: true,
      selected: selected,
      label: label,
      child: GestureDetector(
        key: Key('language_option_$code'),
        onTap: onTap,
        child: AnimatedContainer(
          duration: CivicDuration.base,
          curve: CivicCurves.emphasised,
          padding: const EdgeInsets.all(CivicSpace.l),
          decoration: BoxDecoration(
            gradient: selected
                ? LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: <Color>[
                      colors.accent.withValues(alpha: 0.42),
                      colors.surfaceRaised,
                    ],
                  )
                : null,
            color: selected ? null : colors.surface.withValues(alpha: 0.78),
            borderRadius: CivicRadius.lgAll,
            border: Border.all(
              color: selected ? colors.accentText : colors.border,
              width: selected ? 1.5 : 1,
            ),
          ),
          child: Row(
            children: <Widget>[
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      label,
                      style: TextStyle(
                        fontFamily: 'CivicSans',
                        fontFamilyFallback: const <String>['CivicSansKn'],
                        fontSize: 28,
                        height: 1.3,
                        fontWeight: FontWeight.w600,
                        color: colors.textPrimary,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      hint,
                      style: TextStyle(
                        fontFamily: 'CivicSans',
                        fontFamilyFallback: const <String>['CivicSansKn'],
                        fontSize: 13,
                        height: 1.4,
                        color: colors.textSecondary,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: CivicSpace.m),
              AnimatedContainer(
                duration: CivicDuration.base,
                width: 30,
                height: 30,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: selected ? colors.accent : const Color(0x00000000),
                  border: Border.all(
                    color: selected ? colors.accent : colors.border,
                    width: 1.5,
                  ),
                ),
                child: selected
                    ? Center(
                        child: CivicIcon(
                          CivicGlyph.check,
                          size: 15,
                          color: colors.accentOn,
                          strokeWidth: 2.2,
                        ),
                      )
                    : null,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
