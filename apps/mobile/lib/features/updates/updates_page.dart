import 'package:civic_nexus/core/community/community_api.dart';
import 'package:civic_nexus/core/community/community_models.dart';
import 'package:civic_nexus/core/community/deep_link.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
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
    final AsyncValue<List<AppNotification>> updates = ref.watch(notificationsProvider);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.updatesTitle)),
      body: SafeArea(
        child: updates.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (Object error, StackTrace _) => Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: <Widget>[
                  Text(
                    error is ApiException
                        ? localizedApiError(l10n, error)
                        : l10n.updatesFailed,
                    textAlign: TextAlign.center,
                  ),
                  const SizedBox(height: 16),
                  OutlinedButton(
                    onPressed: () => ref.invalidate(notificationsProvider),
                    child: Text(l10n.retryLabel),
                  ),
                ],
              ),
            ),
          ),
          data: (List<AppNotification> items) {
            if (items.isEmpty) {
              return Center(child: Text(l10n.updatesEmpty));
            }
            return ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: items.length,
              separatorBuilder: (_, int __) => const SizedBox(height: 8),
              itemBuilder: (BuildContext context, int index) {
                final AppNotification item = items[index];
                return Card(
                  key: Key('update_${item.id}'),
                  child: ListTile(
                    title: Text(item.title),
                    subtitle: Text('${item.body}\n${shortDate(item.createdAt)}'),
                    isThreeLine: true,
                    onTap: () {
                      // The root listener pushes this path, so a tap here and a
                      // push-notification tap share one code path.
                      ref.read(pendingDeepLinkProvider.notifier).state = complaintPath(
                        item.complaintId,
                      );
                    },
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
