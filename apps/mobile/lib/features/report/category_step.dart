import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/features/report/report_flow_controller.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:civic_nexus/l10n/report_labels.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// One icon per category, big enough to tap without reading.
class CategoryStep extends ConsumerWidget {
  const CategoryStep({super.key});

  static const Map<ReportCategory, IconData> _icons = <ReportCategory, IconData>{
    ReportCategory.pothole: Icons.construction,
    ReportCategory.roadDamage: Icons.add_road,
    ReportCategory.garbage: Icons.delete_outline,
    ReportCategory.drainage: Icons.water_damage_outlined,
    ReportCategory.waterLogging: Icons.flood_outlined,
    ReportCategory.other: Icons.more_horiz,
  };

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final ThemeData theme = Theme.of(context);

    return GridView.count(
      padding: const EdgeInsets.all(16),
      crossAxisCount: 2,
      mainAxisSpacing: 12,
      crossAxisSpacing: 12,
      childAspectRatio: 1.1,
      children: <Widget>[
        for (final ReportCategory category in ReportCategory.values)
          Material(
            color: theme.colorScheme.surfaceContainerHighest,
            borderRadius: BorderRadius.circular(16),
            child: InkWell(
              key: Key('report_category_${category.name}'),
              borderRadius: BorderRadius.circular(16),
              onTap: () => ref
                  .read(reportFlowProvider.notifier)
                  .chooseCategory(category),
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: <Widget>[
                    Icon(
                      _icons[category],
                      size: 48,
                      color: theme.colorScheme.primary,
                    ),
                    const SizedBox(height: 12),
                    Text(
                      categoryLabel(l10n, category),
                      textAlign: TextAlign.center,
                      style: theme.textTheme.titleMedium,
                    ),
                  ],
                ),
              ),
            ),
          ),
      ],
    );
  }
}
