import 'package:civic_nexus/core/community/community_api.dart';
import 'package:civic_nexus/core/community/community_models.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/design/aurora.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/components/civic_states.dart';
import 'package:civic_nexus/design/tokens.dart';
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
    final CivicColors colors = CivicThemeColors.of(context);
    final AsyncValue<List<WardStat>> wards = ref.watch(wardStatsProvider);
    final String languageCode = Localizations.localeOf(context).languageCode;

    return Scaffold(
      appBar: AppBar(title: Text(l10n.wardsTitle)),
      body: AuroraBackground(
        intensity: 0.7,
        child: SafeArea(
          top: false,
          child: wards.when(
            loading: () => const Center(
              child: Padding(
                padding: EdgeInsets.all(CivicSpace.xl),
                child: CivicSkeletonList(),
              ),
            ),
            error: (Object error, StackTrace _) => CivicErrorState(
              message: localizedApiError(l10n, error),
              retryLabel: l10n.retryLabel,
              onRetry: () => ref.invalidate(wardStatsProvider),
            ),
            data: (List<WardStat> items) => ListView(
              padding: const EdgeInsets.fromLTRB(
                CivicSpace.xl,
                CivicSpace.m,
                CivicSpace.xl,
                CivicSpace.xxl,
              ),
              children: <Widget>[
                Text(
                  l10n.wardsIntro,
                  style: TextStyle(
                    fontFamily: 'CivicSans',
                    fontFamilyFallback: const <String>['CivicSansKn'],
                    fontSize: 14,
                    height: 1.55,
                    color: colors.textSecondary,
                  ),
                ),
                const SizedBox(height: CivicSpace.l),
                for (final WardStat ward in items) ...<Widget>[
                  Container(
                    key: Key('ward_${ward.code}'),
                    padding: const EdgeInsets.all(CivicSpace.l),
                    decoration: BoxDecoration(
                      color: colors.surface.withValues(alpha: 0.82),
                      borderRadius: CivicRadius.lgAll,
                      border: Border.all(color: colors.border),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: <Widget>[
                        Row(
                          children: <Widget>[
                            Text(
                              ward.code,
                              style: TextStyle(
                                fontFamily: 'CivicMono',
                                fontSize: 11,
                                letterSpacing: 1,
                                color: colors.accentText,
                                fontFeatures: const <FontFeature>[
                                  FontFeature.tabularFigures(),
                                ],
                              ),
                            ),
                            const Spacer(),
                            CivicIcon(
                              CivicGlyph.grid,
                              size: 16,
                              color: colors.textSecondary,
                            ),
                          ],
                        ),
                        const SizedBox(height: CivicSpace.xs),
                        Text(
                          '${ward.wardNumber}. '
                          '${languageCode == 'kn' ? ward.nameKn : ward.nameEn}',
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            fontFamily: 'CivicSans',
                            fontFamilyFallback: const <String>['CivicSansKn'],
                            fontSize: 19,
                            height: 1.3,
                            fontWeight: FontWeight.w600,
                            color: colors.textPrimary,
                          ),
                        ),
                        const SizedBox(height: CivicSpace.m),
                        Row(
                          children: <Widget>[
                            Expanded(
                              child: _Stat(
                                value: l10n.wardsOpen(ward.openCount),
                                tone: colors.warning,
                              ),
                            ),
                            Expanded(
                              child: _Stat(
                                value: l10n.wardsResolved(ward.resolvedCount),
                                tone: colors.success,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: CivicSpace.s),
                        Text(
                          ward.avgResolutionHours == null
                              ? l10n.wardsNoAvg
                              : l10n.wardsAvg(
                                  ward.avgResolutionHours!.toStringAsFixed(1),
                                ),
                          style: TextStyle(
                            fontFamily: 'CivicSans',
                            fontFamilyFallback: const <String>['CivicSansKn'],
                            fontSize: 12,
                            height: 1.4,
                            color: colors.textSecondary,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: CivicSpace.m),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// A count with a small coloured marker, aligned so wards can be scanned fast.
class _Stat extends StatelessWidget {
  const _Stat({required this.value, required this.tone});

  final String value;
  final Color tone;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: <Widget>[
        Container(
          width: 7,
          height: 7,
          decoration: BoxDecoration(color: tone, shape: BoxShape.circle),
        ),
        const SizedBox(width: CivicSpace.s - 2),
        Flexible(
          child: Text(
            value,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontFamily: 'CivicSans',
              fontFamilyFallback: const <String>['CivicSansKn'],
              fontSize: 13,
              height: 1.4,
              fontWeight: FontWeight.w600,
              color: Theme.of(context).colorScheme.onSurface,
            ),
          ),
        ),
      ],
    );
  }
}
