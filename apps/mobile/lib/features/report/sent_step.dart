import 'package:civic_nexus/core/reports/report_queue.dart';
import 'package:civic_nexus/features/report/report_flow_controller.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:civic_nexus/l10n/report_labels.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

/// Result screen: either "sent, complaint #n" (with the AI verdict as it arrives)
/// or "saved on this phone, will send when online".
class SentStep extends ConsumerWidget {
  const SentStep({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final ThemeData theme = Theme.of(context);
    final ReportFlowState state = ref.watch(reportFlowProvider);
    final ReportQueue queue = ref.read(reportQueueProvider.notifier);

    void finish() {
      ref.read(reportFlowProvider.notifier).reset();
      context.go('/home');
    }

    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        children: <Widget>[
          const Spacer(),
          Icon(
            state.queued ? Icons.cloud_off_outlined : Icons.check_circle_outline,
            size: 72,
            color: state.queued ? theme.colorScheme.tertiary : Colors.green,
          ),
          const SizedBox(height: 16),
          Text(
            state.queued ? l10n.queuedTitle : l10n.sentTitle,
            textAlign: TextAlign.center,
            style: theme.textTheme.headlineSmall,
          ),
          const SizedBox(height: 8),
          Text(
            state.queued
                ? l10n.queuedBody
                : l10n.sentBody(state.outcome?.complaintId ?? 0),
            key: const Key('sent_body'),
            textAlign: TextAlign.center,
            style: theme.textTheme.bodyLarge,
          ),
          const SizedBox(height: 16),
          if (state.queued)
            OutlinedButton.icon(
              key: const Key('send_queued_now'),
              onPressed: () => queue.sync(force: true),
              icon: const Icon(Icons.send_outlined),
              label: Text(l10n.queueRetry),
            )
          else if (state.ai != null)
            Card(
              key: const Key('ai_suggestion'),
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Row(
                  children: <Widget>[
                    Icon(Icons.auto_awesome, color: theme.colorScheme.primary),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        l10n.aiSuggestion(
                          apiCategoryLabel(l10n, state.ai!.category),
                          severityLabel(l10n, state.ai!.severity),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            )
          else if (state.aiPending)
            Row(
              key: const Key('ai_checking'),
              mainAxisAlignment: MainAxisAlignment.center,
              children: <Widget>[
                const SizedBox(
                  width: 16,
                  height: 16,
                  child: CircularProgressIndicator(strokeWidth: 2),
                ),
                const SizedBox(width: 8),
                Text(l10n.aiChecking),
              ],
            ),
          const Spacer(),
          SizedBox(
            width: double.infinity,
            height: 56,
            child: FilledButton(
              key: const Key('done_button'),
              onPressed: finish,
              child: Text(l10n.doneButton),
            ),
          ),
        ],
      ),
    );
  }
}
