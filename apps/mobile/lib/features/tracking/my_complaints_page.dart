import 'package:civic_nexus/core/community/community_api.dart';
import 'package:civic_nexus/core/community/community_models.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:civic_nexus/l10n/community_labels.dart';
import 'package:civic_nexus/l10n/report_labels.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

/// Every complaint the signed-in citizen has filed, newest first.
class MyComplaintsPage extends ConsumerWidget {
  const MyComplaintsPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final AsyncValue<List<ComplaintSummary>> complaints = ref.watch(myComplaintsProvider);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.myComplaintsTitle)),
      body: SafeArea(
        child: complaints.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (Object error, StackTrace _) => _Message(
            text: error is ApiException
                ? localizedApiError(l10n, error)
                : l10n.myComplaintsError,
            onRetry: () => ref.invalidate(myComplaintsProvider),
            retryLabel: l10n.retryLabel,
          ),
          data: (List<ComplaintSummary> items) {
            if (items.isEmpty) {
              return _Message(text: l10n.myComplaintsEmpty);
            }
            return ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: items.length,
              separatorBuilder: (_, int __) => const SizedBox(height: 8),
              itemBuilder: (BuildContext context, int index) {
                final ComplaintSummary item = items[index];
                return Card(
                  key: Key('complaint_${item.id}'),
                  child: ListTile(
                    title: Text('#${item.id} · ${categoryLabel(l10n, item.category)}'),
                    subtitle: Text(
                      '${statusLabel(l10n, item.status)} · '
                      '${l10n.affectedCount(item.affectedCount)}',
                    ),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () => context.push('/complaints/${item.id}'),
                  ),
                );
              },
            );
          },
        ),
      ),
    );
  }
}

/// A short centered message with an optional retry button.
class _Message extends StatelessWidget {
  const _Message({required this.text, this.onRetry, this.retryLabel});

  final String text;
  final VoidCallback? onRetry;
  final String? retryLabel;

  @override
  Widget build(BuildContext context) {
    final ThemeData theme = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: <Widget>[
            Text(text, textAlign: TextAlign.center, style: theme.textTheme.bodyLarge),
            if (onRetry != null && retryLabel != null) ...<Widget>[
              const SizedBox(height: 16),
              OutlinedButton(onPressed: onRetry, child: Text(retryLabel!)),
            ],
          ],
        ),
      ),
    );
  }
}
