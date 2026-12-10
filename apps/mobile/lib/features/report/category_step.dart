import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/design/components/civic_category_tile.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/features/report/report_flow_controller.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:civic_nexus/l10n/report_labels.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// One large glyph per category, big enough to tap without reading.
class CategoryStep extends ConsumerWidget {
  const CategoryStep({super.key});

  static const Map<ReportCategory, CivicGlyph> _glyphs =
      <ReportCategory, CivicGlyph>{
        ReportCategory.pothole: CivicGlyph.pothole,
        ReportCategory.roadDamage: CivicGlyph.road,
        ReportCategory.garbage: CivicGlyph.garbage,
        ReportCategory.drainage: CivicGlyph.drainage,
        ReportCategory.waterLogging: CivicGlyph.drainage,
        ReportCategory.other: CivicGlyph.grid,
      };

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final CivicColors colors = CivicThemeColors.of(context);

    return ListView(
      padding: const EdgeInsets.fromLTRB(
        CivicSpace.xl,
        CivicSpace.s,
        CivicSpace.xl,
        CivicSpace.xl,
      ),
      children: <Widget>[
        Text(
          l10n.reportCategorySubtitle,
          style: TextStyle(
            fontFamily: 'CivicSans',
            fontFamilyFallback: const <String>['CivicSansKn'],
            fontSize: 15,
            height: 1.5,
            color: colors.textSecondary,
          ),
        ),
        const SizedBox(height: CivicSpace.l),
        // Wrap, not a fixed-height grid: every tile grows with the text scale.
        LayoutBuilder(
          builder: (BuildContext context, BoxConstraints constraints) {
            final double tileWidth =
                (constraints.maxWidth - CivicSpace.m) / 2;
            return Wrap(
              spacing: CivicSpace.m,
              runSpacing: CivicSpace.m,
              children: <Widget>[
                for (final ReportCategory category
                    in ReportCategory.values)
                  SizedBox(
                    width: tileWidth,
                    child: CivicCategoryTile(
                      key: Key('report_category_${category.name}'),
                      glyph: _glyphs[category]!,
                      label: categoryLabel(l10n, category),
                      selected: false,
                      onTap: () => ref
                          .read(reportFlowProvider.notifier)
                          .chooseCategory(category),
                    ),
                  ),
              ],
            );
          },
        ),
      ],
    );
  }
}
