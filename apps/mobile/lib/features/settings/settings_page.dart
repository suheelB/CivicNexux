import 'package:civic_nexus/core/auth/auth_controller.dart';
import 'package:civic_nexus/core/config/app_config.dart';
import 'package:civic_nexus/core/locale/locale_controller.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// Settings: language, account (sign out, DPDP data deletion) and versions.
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
    final ThemeData theme = Theme.of(context);
    final Locale locale = ref.watch(localeControllerProvider);
    final AuthSession? session = ref.watch(authControllerProvider);
    final AppConfig config = ref.watch(appConfigProvider);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.settingsTitle)),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.symmetric(vertical: 8),
          children: <Widget>[
            _SectionHeader(title: l10n.settingsLanguageTitle),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Text(
                l10n.settingsLanguageSubtitle,
                style: theme.textTheme.bodySmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
            ),
            _LanguageTile(
              tileKey: const Key('settings_language_kn'),
              label: l10n.kannada,
              selected: locale.languageCode == 'kn',
              onTap: () => ref
                  .read(localeControllerProvider.notifier)
                  .setLocale(const Locale('kn')),
            ),
            _LanguageTile(
              tileKey: const Key('settings_language_en'),
              label: l10n.english,
              selected: locale.languageCode == 'en',
              onTap: () => ref
                  .read(localeControllerProvider.notifier)
                  .setLocale(const Locale('en')),
            ),
            const Divider(height: 24),
            _SectionHeader(title: l10n.settingsAccountTitle),
            ListTile(
              leading: Icon(
                session != null
                    ? Icons.verified_user_outlined
                    : Icons.person_off_outlined,
              ),
              title: Text(
                session != null ? l10n.settingsSignedIn : l10n.settingsSignedOut,
              ),
            ),
            ListTile(
              key: const Key('delete_data'),
              leading: Icon(Icons.delete_outline, color: theme.colorScheme.error),
              title: Text(
                l10n.settingsDeleteData,
                style: TextStyle(color: theme.colorScheme.error),
              ),
              subtitle: Text(l10n.settingsDeleteDataBody),
              onTap: session == null
                  ? null
                  : () => _deleteData(context, ref, l10n),
            ),
            ListTile(
              key: const Key('sign_out'),
              leading: const Icon(Icons.logout),
              title: Text(l10n.settingsSignOut),
              onTap: session == null
                  ? null
                  : () => ref.read(authControllerProvider.notifier).signOut(),
            ),
            const Divider(height: 24),
            _SectionHeader(title: l10n.settingsAboutTitle),
            ListTile(
              leading: const Icon(Icons.info_outline),
              title: Text(l10n.appVersionLabel),
              trailing: Text(config.appVersion),
            ),
            ListTile(
              leading: const Icon(Icons.description_outlined),
              title: Text(l10n.consentVersionLabel),
              trailing: Text(config.consentVersion),
            ),
          ],
        ),
      ),
    );
  }
}

/// One language row; the check mark shows the active language.
class _LanguageTile extends StatelessWidget {
  const _LanguageTile({
    required this.tileKey,
    required this.label,
    required this.selected,
    required this.onTap,
  });

  final Key tileKey;
  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return ListTile(
      key: tileKey,
      title: Text(label),
      trailing: selected ? const Icon(Icons.check, size: 24) : null,
      onTap: onTap,
    );
  }
}

/// A small heading that separates the settings groups.
class _SectionHeader extends StatelessWidget {
  const _SectionHeader({required this.title});

  final String title;

  @override
  Widget build(BuildContext context) {
    final ThemeData theme = Theme.of(context);

    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
      child: Text(
        title,
        style: theme.textTheme.titleSmall?.copyWith(
          color: theme.colorScheme.primary,
          fontWeight: FontWeight.w700,
        ),
      ),
    );
  }
}
