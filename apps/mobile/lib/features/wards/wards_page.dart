import 'package:civic_nexus/core/community/community_api.dart';
import 'package:civic_nexus/core/community/community_models.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// Every ward's open/resolved counts and average fix time. Public: no sign-in
/// data is shown, and the screen reads the same endpoint the anonymous map uses.
class WardsPage extends ConsumerWidget {
  const WardsPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final ThemeData theme = Theme.of(context);
    final AsyncValue<List<WardStat>> wards = ref.watch(wardStatsProvider);
    final String languageCode = Localizations.localeOf(context).languageCode;

    return Scaffold(
      appBar: AppBar(title: Text(l10n.wardsTitle)),
      body: SafeArea(
        child: wards.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (Object error, StackTrace _) => Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: <Widget>[
                  Text(localizedApiError(l10n, error), textAlign: TextAlign.center),
                  const SizedBox(height: 16),
                  OutlinedButton(
                    onPressed: () => ref.invalidate(wardStatsProvider),
                    child: Text(l10n.retryLabel),
                  ),
                ],
              ),
            ),
          ),
          data: (List<WardStat> items) => ListView(
            padding: const EdgeInsets.all(20),
            children: <Widget>[
              Text(l10n.wardsIntro, style: theme.textTheme.bodyMedium),
              const SizedBox(height: 16),
              for (final WardStat ward in items)
                Card(
                  key: Key('ward_${ward.code}'),
                  child: ListTile(
                    title: Text(
                      '${ward.wardNumber}. '
                      '${languageCode == 'kn' ? ward.nameKn : ward.nameEn}',
                    ),
                    subtitle: Text(
                      '${l10n.wardsOpen(ward.openCount)} · '
                      '${l10n.wardsResolved(ward.resolvedCount)}\n'
                      '${ward.avgResolutionHours == null ? l10n.wardsNoAvg : l10n.wardsAvg(ward.avgResolutionHours!.toStringAsFixed(1))}',
                    ),
                    isThreeLine: true,
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
