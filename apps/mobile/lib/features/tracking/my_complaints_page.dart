import 'package:civic_nexus/core/community/community_api.dart';
import 'package:civic_nexus/core/community/community_models.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/design/aurora.dart';
import 'package:civic_nexus/design/components/civic_complaint_card.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_states.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:civic_nexus/l10n/community_labels.dart';
import 'package:civic_nexus/l10n/report_labels.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

/// Every complaint the signed-in citizen has filed, newest first.
class MyComplaintsPage extends ConsumerWidget {
  const MyComplaintsPage({super.key});

  CivicStatusTone _tone(ComplaintState status) {
    if (status == ComplaintState.resolved || status == ComplaintState.closed) {
      return CivicStatusTone.resolved;
    }
    if (status == ComplaintState.rejected ||
        status == ComplaintState.duplicate) {
      return CivicStatusTone.rejected;
    }
    if (status == ComplaintState.inProgress ||
        status == ComplaintState.dispatched ||
        status == ComplaintState.acknowledged) {
      return CivicStatusTone.waiting;
    }
    return CivicStatusTone.active;
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final AsyncValue<List<ComplaintSummary>> complaints =
        ref.watch(myComplaintsProvider);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.myComplaintsTitle)),
      body: AuroraBackground(
        child: SafeArea(
          top: false,
          child: complaints.when(
            loading: () => const Padding(
              padding: EdgeInsets.all(CivicSpace.xl),
              child: CivicSkeletonList(),
            ),
            error: (Object error, StackTrace _) => CivicErrorState(
              message: error is ApiException
                  ? localizedApiError(l10n, error)
                  : l10n.myComplaintsError,
              retryLabel: l10n.retryLabel,
              onRetry: () => ref.invalidate(myComplaintsProvider),
            ),
            data: (List<ComplaintSummary> items) {
              if (items.isEmpty) {
                return CivicEmptyState(
                  title: l10n.myComplaintsEmpty,
                  body: l10n.timelineWaiting,
                  actionLabel: l10n.reportProblem,
                  glyph: CivicGlyph.grid,
                  onAction: () => context.push('/report'),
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
                  final ComplaintSummary item = items[index];
                  return CivicComplaintCard(
                    key: Key('complaint_${item.id}'),
                    complaintId:
                        'DVG-${item.id.toString().padLeft(4, '0')}',
                    title: categoryLabel(l10n, item.category),
                    statusLabel: statusLabel(l10n, item.status),
                    slaLabel: shortDate(item.createdAt),
                    tone: _tone(item.status),
                    onTap: () => context.push('/complaints/${item.id}'),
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
