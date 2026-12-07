import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

/// The three categories a citizen can report, matching the API's
/// `ComplaintCategory` values the AI service verifies.
enum ReportCategory { pothole, garbage, drainage }

/// Home: one large "Report a problem" action and the three category shortcuts.
class HomePage extends ConsumerWidget {
  const HomePage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final ThemeData theme = Theme.of(context);

    void notYetAvailable() {
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(l10n.reportComingSoon)));
    }

    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.homeTitle),
        actions: <Widget>[
          IconButton(
            key: const Key('settings_button'),
            tooltip: l10n.settingsButton,
            iconSize: 28,
            onPressed: () => context.push('/settings'),
            icon: const Icon(Icons.settings_outlined),
          ),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: <Widget>[
            Text(
              l10n.homeGreeting,
              style: theme.textTheme.titleMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              l10n.homeSubtitle,
              style: theme.textTheme.bodyLarge,
            ),
            const SizedBox(height: 24),
            SizedBox(
              height: 96,
              child: FilledButton.icon(
                key: const Key('report_problem'),
                onPressed: notYetAvailable,
                icon: const Icon(Icons.add_a_photo_outlined, size: 32),
                label: Text(
                  l10n.reportProblem,
                  style: theme.textTheme.titleLarge?.copyWith(
                    color: theme.colorScheme.onPrimary,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
            ),
            const SizedBox(height: 32),
            Text(
              l10n.categoriesTitle,
              style: theme.textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(height: 12),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Expanded(
                  child: _CategoryTile(
                    category: ReportCategory.pothole,
                    icon: Icons.construction,
                    label: l10n.categoryPothole,
                    onTap: notYetAvailable,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _CategoryTile(
                    category: ReportCategory.garbage,
                    icon: Icons.delete_outline,
                    label: l10n.categoryGarbage,
                    onTap: notYetAvailable,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _CategoryTile(
                    category: ReportCategory.drainage,
                    icon: Icons.water_damage_outlined,
                    label: l10n.categoryDrainage,
                    onTap: notYetAvailable,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 24),
            Chip(
              avatar: Icon(
                Icons.place_outlined,
                size: 18,
                color: theme.colorScheme.primary,
              ),
              label: Text(l10n.scopeNote),
            ),
          ],
        ),
      ),
    );
  }
}

/// A big icon + label button, sized for one-handed use and low literacy.
class _CategoryTile extends StatelessWidget {
  const _CategoryTile({
    required this.category,
    required this.icon,
    required this.label,
    required this.onTap,
  });

  final ReportCategory category;
  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final ThemeData theme = Theme.of(context);

    return Material(
      color: theme.colorScheme.surfaceContainerHighest,
      borderRadius: BorderRadius.circular(16),
      child: InkWell(
        key: Key('category_${category.name}'),
        borderRadius: BorderRadius.circular(16),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 20),
          child: Column(
            children: <Widget>[
              Icon(icon, size: 40, color: theme.colorScheme.primary),
              const SizedBox(height: 10),
              Text(
                label,
                textAlign: TextAlign.center,
                style: theme.textTheme.labelLarge,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
