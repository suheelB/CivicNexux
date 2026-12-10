import 'package:civic_nexus/core/auth/auth_controller.dart';
import 'package:civic_nexus/core/config/app_config.dart';
import 'package:civic_nexus/core/locale/locale_controller.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/design/aurora.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/components/civic_toggles.dart';
import 'package:civic_nexus/design/theme.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter/foundation.dart' show kDebugMode;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

/// Settings: appearance, language, account (sign out, DPDP data deletion) and
/// versions.
class SettingsPage extends ConsumerWidget {
  const SettingsPage({super.key});

  Future<void> _deleteData(
    BuildContext context,
    WidgetRef ref,
    AppLocalizations l10n,
  ) async {
    final bool? confirmed = await showDialog<bool>(
      context: context,
      builder: (BuildContext dialogContext) => AlertDialog(
        title: Text(l10n.settingsDeleteData),
        content: Text(l10n.settingsDeleteDataBody),
        actions: <Widget>[
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(false),
            child: Text(l10n.cancelLabel),
          ),
          FilledButton(
            key: const Key('delete_confirm'),
            onPressed: () => Navigator.of(dialogContext).pop(true),
            child: Text(l10n.settingsDeleteConfirm),
          ),
        ],
      ),
    );
    if (confirmed != true || !context.mounted) {
      return;
    }

    try {
      await ref.read(authControllerProvider.notifier).deleteAccount();
      if (!context.mounted) {
        return;
      }
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(l10n.settingsDeleteDone)));
    } on ApiException catch (error) {
      if (!context.mounted) {
        return;
      }
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(
          SnackBar(content: Text(localizedApiError(l10n, error))),
        );
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final CivicColors colors = CivicThemeColors.of(context);
    final Locale locale = ref.watch(localeControllerProvider);
    final AuthSession? session = ref.watch(authControllerProvider);
    final AppConfig config = ref.watch(appConfigProvider);
    final bool reduceMotion = ref.watch(reduceMotionProvider);
    final bool lite = ref.watch(liteEffectsProvider);
    final bool isDark = Theme.of(context).brightness == Brightness.dark;

    return Scaffold(
      appBar: AppBar(title: Text(l10n.settingsTitle)),
      body: AuroraBackground(
        intensity: 0.7,
        child: SafeArea(
          top: false,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(
              CivicSpace.xl,
              CivicSpace.m,
              CivicSpace.xl,
              CivicSpace.xxl,
            ),
            children: <Widget>[
              Container(
                padding: const EdgeInsets.all(CivicSpace.l),
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: <Color>[
                      colors.accent.withValues(alpha: 0.42),
                      colors.surfaceRaised,
                    ],
                  ),
                  borderRadius: CivicRadius.lgAll,
                  border: Border.all(color: colors.border),
                ),
                child: Row(
                  children: <Widget>[
                    const CivicBrandMark(size: 46, glow: true),
                    const SizedBox(width: CivicSpace.m),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: <Widget>[
                          Text(
                            l10n.appName,
                            style: TextStyle(
                              fontFamily: 'CivicSans',
                              fontFamilyFallback: const <String>[
                                'CivicSansKn',
                              ],
                              fontSize: 18,
                              height: 1.3,
                              fontWeight: FontWeight.w600,
                              color: colors.textPrimary,
                            ),
                          ),
                          Text(
                            l10n.settingsSignedIn,
                            style: TextStyle(
                              fontFamily: 'CivicMono',
                              fontSize: 10,
                              letterSpacing: 0.6,
                              color: colors.textSecondary,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),

              _SectionHeader(title: l10n.settingsAccountTitle),
              _SettingRow(
                glyph: session != null
                    ? CivicGlyph.check
                    : CivicGlyph.warning,
                title: session != null
                    ? l10n.settingsSignedIn
                    : l10n.settingsSignedOut,
              ),
              _SettingRow(
                rowKey: const Key('delete_data'),
                glyph: CivicGlyph.warning,
                title: l10n.settingsDeleteData,
                subtitle: l10n.settingsDeleteDataBody,
                danger: true,
                onTap: session == null
                    ? null
                    : () => _deleteData(context, ref, l10n),
              ),
              _SettingRow(
                rowKey: const Key('sign_out'),
                glyph: CivicGlyph.chevron,
                title: l10n.settingsSignOut,
                onTap: session == null
                    ? null
                    : () => ref.read(authControllerProvider.notifier).signOut(),
              ),

              _SectionHeader(title: l10n.settingsLanguageTitle),
              _SettingRow(
                rowKey: const Key('settings_language_kn'),
                glyph: CivicGlyph.grid,
                title: l10n.kannada,
                trailing: locale.languageCode == 'kn'
                    ? CivicIcon(
                        CivicGlyph.check,
                        size: 18,
                        color: colors.accentText,
                      )
                    : null,
                onTap: () => ref
                    .read(localeControllerProvider.notifier)
                    .setLocale(const Locale('kn')),
              ),
              _SettingRow(
                rowKey: const Key('settings_language_en'),
                glyph: CivicGlyph.grid,
                title: l10n.english,
                trailing: locale.languageCode == 'en'
                    ? CivicIcon(
                        CivicGlyph.check,
                        size: 18,
                        color: colors.accentText,
                      )
                    : null,
                onTap: () => ref
                    .read(localeControllerProvider.notifier)
                    .setLocale(const Locale('en')),
              ),

              _SectionHeader(title: l10n.galleryThemeLabel),
              _SettingRow(
                glyph: isDark ? CivicGlyph.moon : CivicGlyph.sun,
                title: l10n.galleryThemeLabel,
                onTap: () => ref.read(appThemeProvider.notifier).cycle(),
                trailing: CivicThemeToggle(
                  isDark: isDark,
                  semanticLabel: l10n.galleryThemeLabel,
                  onPressed: () => ref.read(appThemeProvider.notifier).cycle(),
                ),
              ),
              _SettingRow(
                glyph: CivicGlyph.clock,
                title: l10n.galleryMotionLabel,
                trailing: CivicSwitch(
                  value: reduceMotion,
                  semanticLabel: l10n.galleryMotionLabel,
                  onChanged: (bool value) =>
                      ref.read(reduceMotionProvider.notifier).setEnabled(value),
                ),
              ),
              _SettingRow(
                glyph: CivicGlyph.grid,
                title: l10n.galleryLiteLabel,
                trailing: CivicSwitch(
                  value: lite,
                  semanticLabel: l10n.galleryLiteLabel,
                  onChanged: (bool value) =>
                      ref.read(liteEffectsProvider.notifier).setEnabled(value),
                ),
              ),

              _SectionHeader(title: l10n.settingsAboutTitle),
              // Values sit on their own line: at 200% a trailing version number
              // leaves the label one character wide.
              _SettingRow(
                glyph: CivicGlyph.grid,
                title: l10n.appVersionLabel,
                subtitle: config.appVersion,
              ),
              _SettingRow(
                glyph: CivicGlyph.lock,
                title: l10n.consentVersionLabel,
                subtitle: config.consentVersion,
              ),
              // Design-system review surface. Debug builds only: it ships no
              // product behaviour and has no route in release.
              if (kDebugMode)
                _SettingRow(
                  rowKey: const Key('gallery_link'),
                  glyph: CivicGlyph.grid,
                  title: l10n.galleryTitle,
                  onTap: () => context.push('/dev/gallery'),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

/// A settings group label. Sentence case, quiet, with a short accent rule.
class _SectionHeader extends StatelessWidget {
  const _SectionHeader({required this.title});

  final String title;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Padding(
      padding: const EdgeInsets.fromLTRB(0, CivicSpace.xl, 0, CivicSpace.s),
      child: Row(
        children: <Widget>[
          Container(
            width: 14,
            height: 2,
            color: colors.accentText,
          ),
          const SizedBox(width: CivicSpace.s),
          Text(
            title,
            style: TextStyle(
              fontFamily: 'CivicSans',
              fontFamilyFallback: const <String>['CivicSansKn'],
              fontSize: 12,
              height: 1.4,
              fontWeight: FontWeight.w600,
              letterSpacing: 0.2,
              color: colors.textSecondary,
            ),
          ),
        ],
      ),
    );
  }
}

/// One settings row. The whole row is the target; a switch or check can sit at
/// the end without stealing the tap.
class _SettingRow extends StatelessWidget {
  const _SettingRow({
    this.rowKey,
    required this.glyph,
    required this.title,
    this.subtitle,
    this.trailing,
    this.onTap,
    this.danger = false,
  });

  final Key? rowKey;
  final CivicGlyph glyph;
  final String title;
  final String? subtitle;
  final Widget? trailing;
  final VoidCallback? onTap;
  final bool danger;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final Color titleColor = danger ? colors.danger : colors.textPrimary;
    return Padding(
      padding: const EdgeInsets.only(bottom: CivicSpace.s),
      child: GestureDetector(
        key: rowKey,
        behavior: HitTestBehavior.opaque,
        onTap: onTap,
        child: Container(
          constraints: const BoxConstraints(minHeight: 56),
          padding: const EdgeInsets.all(CivicSpace.m),
          decoration: BoxDecoration(
            color: colors.surface.withValues(alpha: 0.82),
            borderRadius: CivicRadius.mdAll,
            border: Border.all(color: colors.border),
          ),
          child: Row(
            children: <Widget>[
              CivicIcon(
                glyph,
                size: 19,
                color: danger ? colors.danger : colors.accentText,
              ),
              const SizedBox(width: CivicSpace.m),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      title,
                      style: TextStyle(
                        fontFamily: 'CivicSans',
                        fontFamilyFallback: const <String>['CivicSansKn'],
                        fontSize: 15,
                        height: 1.4,
                        fontWeight: FontWeight.w500,
                        color: titleColor,
                      ),
                    ),
                    if (subtitle != null) ...<Widget>[
                      const SizedBox(height: 2),
                      Text(
                        subtitle!,
                        style: TextStyle(
                          fontFamily: 'CivicSans',
                          fontFamilyFallback: const <String>['CivicSansKn'],
                          fontSize: 12,
                          height: 1.5,
                          color: colors.textSecondary,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              if (trailing != null) ...<Widget>[
                const SizedBox(width: CivicSpace.s),
                trailing!,
              ],
            ],
          ),
        ),
      ),
    );
  }
}
