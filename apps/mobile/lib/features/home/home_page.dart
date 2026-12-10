import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/core/reports/report_queue.dart';
import 'package:civic_nexus/design/aurora.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/motion.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

/// Home: a live civic signal, one large report action, the citizen's tools and
/// the three common categories.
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
    final CivicColors colors = CivicThemeColors.of(context);
    final QueueState queue = ref.watch(reportQueueProvider);

    return Scaffold(
      body: AuroraBackground(
        child: SafeArea(
          child: ListView(
            padding: const EdgeInsets.fromLTRB(
              CivicSpace.xl,
              CivicSpace.m,
              CivicSpace.xl,
              CivicSpace.xxxl,
            ),
            children: <Widget>[
              Row(
                children: <Widget>[
                  const CivicBrandMark(size: 34),
                  const SizedBox(width: CivicSpace.m),
                  Expanded(
                    child: Text(
                      l10n.scopeNote,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontFamily: 'CivicMono',
                        fontSize: 10,
                        height: 1.4,
                        letterSpacing: 0.4,
                        color: colors.textSecondary,
                      ),
                    ),
                  ),
                  const SizedBox(width: CivicSpace.s),
                  Semantics(
                    button: true,
                    label: l10n.settingsButton,
                    child: GestureDetector(
                      key: const Key('settings_button'),
                      onTap: () => context.push('/settings'),
                      child: Container(
                        width: CivicSpace.touchTarget,
                        height: CivicSpace.touchTarget,
                        decoration: BoxDecoration(
                          color: colors.surface.withValues(alpha: 0.72),
                          shape: BoxShape.circle,
                          border: Border.all(color: colors.border),
                        ),
                        child: Center(
                          child: CivicIcon(
                            CivicGlyph.settings,
                            size: 20,
                            color: colors.textPrimary,
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: CivicSpace.xl),
              Align(
                alignment: Alignment.centerLeft,
                child: CivicSignalPill(label: l10n.homeWelcome),
              ),
              const SizedBox(height: CivicSpace.m),
              CivicHeadline(text: l10n.homeTitle),
              const SizedBox(height: CivicSpace.s),
              Text(
                l10n.homeSubtitle,
                style: TextStyle(
                  fontFamily: 'CivicSans',
                  fontFamilyFallback: const <String>['CivicSansKn'],
                  fontSize: 15,
                  height: 1.55,
                  color: colors.textSecondary,
                ),
              ),
              const SizedBox(height: CivicSpace.xl),
              _ReportAction(
                label: l10n.reportProblem,
                onTap: () => context.push('/report'),
              ),
              if (queue.count > 0) ...<Widget>[
                const SizedBox(height: CivicSpace.m),
                Container(
                  key: const Key('queue_banner'),
                  padding: const EdgeInsets.all(CivicSpace.m),
                  decoration: BoxDecoration(
                    color: colors.surface.withValues(alpha: 0.9),
                    borderRadius: CivicRadius.mdAll,
                    border: Border.all(
                      color: colors.warning.withValues(alpha: 0.55),
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: <Widget>[
                      Row(
                        children: <Widget>[
                          CivicIcon(
                            CivicGlyph.clock,
                            size: 20,
                            color: colors.warning,
                          ),
                          const SizedBox(width: CivicSpace.m),
                          Expanded(
                            child: Text(
                              l10n.queuePending(queue.count),
                              style: TextStyle(
                                fontFamily: 'CivicSans',
                                fontFamilyFallback: const <String>[
                                  'CivicSansKn',
                                ],
                                fontSize: 13,
                                height: 1.5,
                                color: colors.textPrimary,
                              ),
                            ),
                          ),
                        ],
                      ),
                      // The action sits on its own line so a 200% label never
                      // squeezes the message into a narrow column.
                      Align(
                        alignment: Alignment.centerRight,
                        child: queue.syncing
                            ? Padding(
                                padding: const EdgeInsets.all(CivicSpace.s),
                                child: SizedBox(
                                  width: 16,
                                  height: 16,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                    color: colors.warning,
                                  ),
                                ),
                              )
                            : TextButton(
                                key: const Key('queue_retry'),
                                onPressed: () => ref
                                    .read(reportQueueProvider.notifier)
                                    .sync(force: true),
                                child: Text(l10n.queueRetry),
                              ),
                      ),
                    ],
                  ),
                ),
              ],
              const SizedBox(height: CivicSpace.l),
              LayoutBuilder(
                builder: (BuildContext context, BoxConstraints constraints) {
                  final bool large =
                      MediaQuery.textScalerOf(context).scale(1) > 1.3;
                  final List<Widget> tools = <Widget>[
                    _Tool(
                      toolKey: const Key('home_my_complaints'),
                      glyph: CivicGlyph.list,
                      label: l10n.homeMyComplaints,
                      onTap: () => context.push('/complaints'),
                    ),
                    _Tool(
                      toolKey: const Key('home_nearby'),
                      glyph: CivicGlyph.map,
                      label: l10n.homeNearby,
                      onTap: () => context.push('/nearby'),
                    ),
                    _Tool(
                      toolKey: const Key('home_wards'),
                      glyph: CivicGlyph.grid,
                      label: l10n.homeWards,
                      onTap: () => context.push('/wards'),
                    ),
                    _Tool(
                      toolKey: const Key('home_updates'),
                      glyph: CivicGlyph.bell,
                      label: l10n.homeUpdates,
                      onTap: () => context.push('/updates'),
                    ),
                  ];
                  if (!large) {
                    return Row(
                      children: <Widget>[
                        for (int i = 0; i < tools.length; i++) ...<Widget>[
                          if (i > 0) const SizedBox(width: CivicSpace.s),
                          Expanded(child: tools[i]),
                        ],
                      ],
                    );
                  }
                  // Two columns at large text: four narrow columns cut every
                  // label in half.
                  return Column(
                    children: <Widget>[
                      Row(
                        children: <Widget>[
                          Expanded(child: tools[0]),
                          const SizedBox(width: CivicSpace.s),
                          Expanded(child: tools[1]),
                        ],
                      ),
                      const SizedBox(height: CivicSpace.s),
                      Row(
                        children: <Widget>[
                          Expanded(child: tools[2]),
                          const SizedBox(width: CivicSpace.s),
                          Expanded(child: tools[3]),
                        ],
                      ),
                    ],
                  );
                },
              ),
              const SizedBox(height: CivicSpace.xl),
              Text(
                l10n.categoriesTitle,
                style: TextStyle(
                  fontFamily: 'CivicSans',
                  fontFamilyFallback: const <String>['CivicSansKn'],
                  fontSize: 18,
                  height: 1.3,
                  fontWeight: FontWeight.w600,
                  color: colors.textPrimary,
                ),
              ),
              const SizedBox(height: CivicSpace.m),
              LayoutBuilder(
                builder: (BuildContext context, BoxConstraints constraints) {
                  final bool large =
                      MediaQuery.textScalerOf(context).scale(1) > 1.3;
                  final List<Widget> tiles = <Widget>[
                    _CategoryTile(
                      category: ReportCategory.pothole,
                      glyph: CivicGlyph.pothole,
                      label: l10n.categoryPothole,
                      wide: large,
                    ),
                    _CategoryTile(
                      category: ReportCategory.garbage,
                      glyph: CivicGlyph.garbage,
                      label: l10n.categoryGarbage,
                      wide: large,
                    ),
                    _CategoryTile(
                      category: ReportCategory.drainage,
                      glyph: CivicGlyph.drainage,
                      label: l10n.categoryDrainage,
                      wide: large,
                    ),
                  ];
                  if (!large) {
                    return Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: <Widget>[
                        for (int i = 0; i < tiles.length; i++) ...<Widget>[
                          if (i > 0) const SizedBox(width: CivicSpace.s),
                          Expanded(child: tiles[i]),
                        ],
                      ],
                    );
                  }
                  return Column(
                    children: <Widget>[
                      for (final Widget tile in tiles)
                        Padding(
                          padding: const EdgeInsets.only(bottom: CivicSpace.s),
                          child: tile,
                        ),
                    ],
                  );
                },
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// The one glowing action: a tall violet card with an orbit cut into it.
class _ReportAction extends StatelessWidget {
  const _ReportAction({required this.label, required this.onTap});

  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final bool animate = CivicMotionScope.of(context).animate;
    return Semantics(
      button: true,
      label: label,
      child: GestureDetector(
        key: const Key('report_problem'),
        onTap: onTap,
        child: AnimatedContainer(
          duration: animate ? CivicDuration.base : Duration.zero,
          curve: CivicCurves.emphasised,
          constraints: const BoxConstraints(minHeight: 118),
          padding: const EdgeInsets.all(CivicSpace.l),
          decoration: BoxDecoration(
            // Deep violet to near-black violet: white ink keeps 7:1 contrast
            // across the whole fill.
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: <Color>[
                Color.alphaBlend(
                  colors.textPrimary.withValues(alpha: 0.16),
                  colors.accent,
                ),
                Color.alphaBlend(
                  const Color(0xFF000000).withValues(alpha: 0.35),
                  colors.accent,
                ),
              ],
            ),
            borderRadius: CivicRadius.lgAll,
            boxShadow: <BoxShadow>[
              BoxShadow(color: colors.glow, blurRadius: 26, spreadRadius: 1),
            ],
          ),
          child: Row(
            children: <Widget>[
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: <Widget>[
                    Text(
                      label,
                      style: TextStyle(
                        fontFamily: 'CivicSans',
                        fontFamilyFallback: const <String>['CivicSansKn'],
                        fontSize: 22,
                        height: 1.3,
                        fontWeight: FontWeight.w700,
                        color: colors.accentOn,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: CivicSpace.m),
              Container(
                width: 58,
                height: 58,
                decoration: BoxDecoration(
                  color: colors.accentOn.withValues(alpha: 0.16),
                  shape: BoxShape.circle,
                  border: Border.all(
                    color: colors.accentOn.withValues(alpha: 0.28),
                  ),
                ),
                child: Center(
                  child: CivicIcon(
                    CivicGlyph.camera,
                    size: 26,
                    color: colors.accentOn,
                    strokeWidth: 1.9,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

}

/// A compact tool: glyph over a two-line label. Still a 48dp target.
class _Tool extends StatelessWidget {
  const _Tool({
    required this.toolKey,
    required this.glyph,
    required this.label,
    required this.onTap,
  });

  final Key toolKey;
  final CivicGlyph glyph;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Semantics(
      button: true,
      label: label,
      child: GestureDetector(
        key: toolKey,
        onTap: onTap,
        child: Container(
          constraints: const BoxConstraints(minHeight: 84),
          padding: const EdgeInsets.symmetric(
            horizontal: CivicSpace.xs,
            vertical: CivicSpace.m,
          ),
          decoration: BoxDecoration(
            color: colors.surface.withValues(alpha: 0.82),
            borderRadius: CivicRadius.mdAll,
            border: Border.all(color: colors.border),
          ),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: <Widget>[
              CivicIcon(glyph, size: 21, color: colors.accentText),
              const SizedBox(height: CivicSpace.s - 2),
              Text(
                label,
                maxLines: 2,
                textAlign: TextAlign.center,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontFamily: 'CivicSans',
                  fontFamilyFallback: const <String>['CivicSansKn'],
                  fontSize: 11,
                  height: 1.35,
                  fontWeight: FontWeight.w500,
                  color: colors.textPrimary,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// A big icon + label shortcut that opens the report flow with a category chosen.
class _CategoryTile extends StatelessWidget {
  const _CategoryTile({
    required this.category,
    required this.glyph,
    required this.label,
    this.wide = false,
  });

  final ReportCategory category;
  final CivicGlyph glyph;
  final String label;

  /// A full-width row instead of a narrow column, for large text.
  final bool wide;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Semantics(
      button: true,
      label: label,
      child: GestureDetector(
        key: Key('category_${category.name}'),
        onTap: () => context.push('/report', extra: category),
        child: Container(
          constraints: const BoxConstraints(minHeight: 116),
          padding: const EdgeInsets.all(CivicSpace.m),
          decoration: BoxDecoration(
            color: colors.surface.withValues(alpha: 0.82),
            borderRadius: CivicRadius.mdAll,
            border: Border.all(color: colors.border),
          ),
          child: wide
              ? Row(
                  children: <Widget>[
                    Container(
                      width: 38,
                      height: 38,
                      decoration: BoxDecoration(
                        color: colors.accentText.withValues(alpha: 0.14),
                        borderRadius: BorderRadius.circular(CivicRadius.sm),
                      ),
                      child: Center(
                        child: CivicIcon(
                          glyph,
                          size: 22,
                          color: colors.accentText,
                        ),
                      ),
                    ),
                    const SizedBox(width: CivicSpace.m),
                    Expanded(
                      child: Text(
                        label,
                        maxLines: 3,
                        style: TextStyle(
                          fontFamily: 'CivicSans',
                          fontFamilyFallback: const <String>['CivicSansKn'],
                          fontSize: 13,
                          height: 1.4,
                          fontWeight: FontWeight.w600,
                          color: colors.textPrimary,
                        ),
                      ),
                    ),
                  ],
                )
              : Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Container(
                      width: 38,
                      height: 38,
                      decoration: BoxDecoration(
                        color: colors.accentText.withValues(alpha: 0.14),
                        borderRadius: BorderRadius.circular(CivicRadius.sm),
                      ),
                      child: Center(
                        child: CivicIcon(
                          glyph,
                          size: 22,
                          color: colors.accentText,
                        ),
                      ),
                    ),
                    const SizedBox(height: CivicSpace.m),
                    Text(
                      label,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontFamily: 'CivicSans',
                        fontFamilyFallback: const <String>['CivicSansKn'],
                        fontSize: 13,
                        height: 1.4,
                        fontWeight: FontWeight.w600,
                        color: colors.textPrimary,
                      ),
                    ),
                  ],
                ),
        ),
      ),
    );
  }
}
