import 'package:civic_nexus/core/community/community_api.dart';
import 'package:civic_nexus/core/community/community_models.dart';
import 'package:civic_nexus/core/community/deep_link.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/design/aurora.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/components/civic_states.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// The citizen's notification history. Tapping a row opens the complaint it is
/// about, which is the same route a push notification's deep link resolves to.
class UpdatesPage extends ConsumerWidget {
  const UpdatesPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final CivicColors colors = CivicThemeColors.of(context);
    final AsyncValue<List<AppNotification>> updates =
        ref.watch(notificationsProvider);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.updatesTitle)),
      body: AuroraBackground(
        intensity: 0.7,
        child: SafeArea(
          top: false,
          child: updates.when(
            loading: () => const Center(
              child: Padding(
                padding: EdgeInsets.all(CivicSpace.xl),
                child: CivicSkeletonList(),
              ),
            ),
            error: (Object error, StackTrace _) => CivicErrorState(
              message: error is ApiException
                  ? localizedApiError(l10n, error)
                  : l10n.updatesFailed,
              retryLabel: l10n.retryLabel,
              onRetry: () => ref.invalidate(notificationsProvider),
            ),
            data: (List<AppNotification> items) {
              if (items.isEmpty) {
                return CivicEmptyState(
                  title: l10n.updatesEmpty,
                  glyph: CivicGlyph.bell,
                );
              }
              return ListView.separated(
                padding: const EdgeInsets.fromLTRB(
                  CivicSpace.xl,
                  CivicSpace.m,
                  CivicSpace.xl,
                  CivicSpace.xxl,
                ),
                itemCount: items.length,
                separatorBuilder: (_, int __) =>
                    const SizedBox(height: CivicSpace.m),
                itemBuilder: (BuildContext context, int index) {
                  final AppNotification item = items[index];
                  return Semantics(
                    button: true,
                    label: item.title,
                    child: GestureDetector(
                      key: Key('update_${item.id}'),
                      onTap: () {
                        // The root listener pushes this path, so a tap here and
                        // a push-notification tap share one code path.
                        ref
                                .read(pendingDeepLinkProvider.notifier)
                                .state =
                            complaintPath(item.complaintId);
                      },
                      child: Container(
                        padding: const EdgeInsets.all(CivicSpace.l),
                        decoration: BoxDecoration(
                          color: colors.surface.withValues(alpha: 0.82),
                          borderRadius: CivicRadius.lgAll,
                          border: Border.all(color: colors.border),
                        ),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: <Widget>[
                            Container(
                              width: 38,
                              height: 38,
                              decoration: BoxDecoration(
                                color: colors.accentText.withValues(
                                  alpha: 0.12,
                                ),
                                borderRadius: BorderRadius.circular(
                                  CivicRadius.md,
                                ),
                              ),
                              child: Center(
                                child: CivicIcon(
                                  CivicGlyph.bell,
                                  size: 19,
                                  color: colors.accentText,
                                ),
                              ),
                            ),
                            const SizedBox(width: CivicSpace.m),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: <Widget>[
                                  Text(
                                    item.title,
                                    style: TextStyle(
                                      fontFamily: 'CivicSans',
                                      fontFamilyFallback: const <String>[
                                        'CivicSansKn',
                                      ],
                                      fontSize: 15,
                                      height: 1.4,
                                      fontWeight: FontWeight.w600,
                                      color: colors.textPrimary,
                                    ),
                                  ),
                                  const SizedBox(height: 2),
                                  Text(
                                    item.body,
                                    style: TextStyle(
                                      fontFamily: 'CivicSans',
                                      fontFamilyFallback: const <String>[
                                        'CivicSansKn',
                                      ],
                                      fontSize: 13,
                                      height: 1.5,
                                      color: colors.textSecondary,
                                    ),
                                  ),
                                  const SizedBox(height: CivicSpace.xs),
                                  Text(
                                    shortDate(item.createdAt),
                                    style: TextStyle(
                                      fontFamily: 'CivicMono',
                                      fontSize: 10,
                                      height: 1.4,
                                      letterSpacing: 0.4,
                                      color: colors.textSecondary,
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
                },
              );
            },
          ),
        ),
      ),
    );
  }
}
