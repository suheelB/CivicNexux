import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/core/reports/report_queue.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

/// Home: one large "Report a problem" action, the three common categories and a
/// banner for reports waiting in the offline queue.
class HomePage extends ConsumerStatefulWidget {
  const HomePage({super.key});

  @override
  ConsumerState<HomePage> createState() => _HomePageState();
}

class _HomePageState extends ConsumerState<HomePage> {
  @override
  void initState() {
    super.initState();
    // Retry anything left from a previous session.
    Future<void>.microtask(() => ref.read(reportQueueProvider.notifier).load());
  }

  @override
  Widget build(BuildContext context) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final ThemeData theme = Theme.of(context);
    final QueueState queue = ref.watch(reportQueueProvider);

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
            Text(l10n.homeSubtitle, style: theme.textTheme.bodyLarge),
            const SizedBox(height: 24),
            SizedBox(
              height: 96,
              child: FilledButton.icon(
                key: const Key('report_problem'),
                onPressed: () => context.push('/report'),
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
            if (queue.count > 0) ...<Widget>[
              const SizedBox(height: 16),
              Card(
                key: const Key('queue_banner'),
                color: theme.colorScheme.tertiaryContainer,
                child: ListTile(
                  leading: const Icon(Icons.cloud_off_outlined),
                  title: Text(l10n.queuePending(queue.count)),
                  trailing: queue.syncing
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : TextButton(
                          key: const Key('queue_retry'),
                          onPressed: () => ref
                              .read(reportQueueProvider.notifier)
                              .sync(force: true),
                          child: Text(l10n.queueRetry),
                        ),
                ),
              ),
            ],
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
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _CategoryTile(
                    category: ReportCategory.garbage,
                    icon: Icons.delete_outline,
                    label: l10n.categoryGarbage,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _CategoryTile(
                    category: ReportCategory.drainage,
                    icon: Icons.water_damage_outlined,
                    label: l10n.categoryDrainage,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 24),
            // Chunk 10 tracking entry points: own complaints, the nearby map, the
            // public ward report card and the update inbox.
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: <Widget>[
                _Shortcut(
                  key: const Key('home_my_complaints'),
                  icon: Icons.receipt_long_outlined,
                  label: l10n.homeMyComplaints,
                  onTap: () => context.push('/complaints'),
                ),
                _Shortcut(
                  key: const Key('home_nearby'),
                  icon: Icons.map_outlined,
                  label: l10n.homeNearby,
                  onTap: () => context.push('/nearby'),
                ),
                _Shortcut(
                  key: const Key('home_wards'),
                  icon: Icons.assessment_outlined,
                  label: l10n.homeWards,
                  onTap: () => context.push('/wards'),
                ),
                _Shortcut(
                  key: const Key('home_updates'),
                  icon: Icons.notifications_none,
                  label: l10n.homeUpdates,
                  onTap: () => context.push('/updates'),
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

/// A small labelled action that opens one of the tracking screens.
class _Shortcut extends StatelessWidget {
  const _Shortcut({
    super.key,
    required this.icon,
    required this.label,
    required this.onTap,
  });

  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return ActionChip(
      avatar: Icon(icon, size: 18),
      label: Text(label),
      onPressed: onTap,
    );
  }
}

/// A big icon + label shortcut that opens the report flow with a category chosen.
class _CategoryTile extends StatelessWidget {
  const _CategoryTile({
    required this.category,
    required this.icon,
    required this.label,
  });

  final ReportCategory category;
  final IconData icon;
  final String label;

  @override
  Widget build(BuildContext context) {
    final ThemeData theme = Theme.of(context);

    return Material(
      color: theme.colorScheme.surfaceContainerHighest,
      borderRadius: BorderRadius.circular(16),
      child: InkWell(
        key: Key('category_${category.name}'),
        borderRadius: BorderRadius.circular(16),
        onTap: () => context.push('/report', extra: category),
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
