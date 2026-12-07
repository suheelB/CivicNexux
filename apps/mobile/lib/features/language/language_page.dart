import 'package:civic_nexus/core/locale/locale_controller.dart';
import 'package:civic_nexus/core/onboarding/onboarding_controller.dart';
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
    final ThemeData theme = Theme.of(context);

    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: <Widget>[
              Icon(
                Icons.translate,
                size: 56,
                color: theme.colorScheme.primary,
              ),
              const SizedBox(height: 16),
              Text(
                l10n.languageTitle,
                textAlign: TextAlign.center,
                style: theme.textTheme.headlineSmall?.copyWith(
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                l10n.languageSubtitle,
                textAlign: TextAlign.center,
                style: theme.textTheme.bodyMedium?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: 24),
              _LanguageOption(
                code: 'kn',
                label: l10n.languageNameKannada,
                hint: l10n.kannada,
                selected: locale.languageCode == 'kn',
                onTap: () => ref
                    .read(localeControllerProvider.notifier)
                    .setLocale(const Locale('kn')),
              ),
              const SizedBox(height: 12),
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
              SizedBox(
                height: 56,
                child: FilledButton(
                  key: const Key('language_continue'),
                  onPressed: () => ref
                      .read(onboardingControllerProvider.notifier)
                      .finishLanguage(),
                  child: Text(l10n.continueLabel),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// One large language card: native name plus the language's own name for itself.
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
    final ThemeData theme = Theme.of(context);

    return Material(
      color: selected
          ? theme.colorScheme.primaryContainer
          : theme.colorScheme.surfaceContainerHighest,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(
          color: selected ? theme.colorScheme.primary : Colors.transparent,
          width: 2,
        ),
      ),
      child: InkWell(
        key: Key('language_option_$code'),
        borderRadius: BorderRadius.circular(16),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 20),
          child: Row(
            children: <Widget>[
              Icon(
                selected
                    ? Icons.radio_button_checked
                    : Icons.radio_button_unchecked,
                size: 28,
                color: theme.colorScheme.primary,
              ),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      label,
                      style: theme.textTheme.titleLarge?.copyWith(
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      hint,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: theme.colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
