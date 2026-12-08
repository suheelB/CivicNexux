import 'package:civic_nexus/core/community/community_api.dart';
import 'package:civic_nexus/core/community/community_models.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:civic_nexus/l10n/community_labels.dart';
import 'package:civic_nexus/l10n/report_labels.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// One complaint: status, before/after photos and the timeline of what happened.
class ComplaintDetailPage extends ConsumerStatefulWidget {
  const ComplaintDetailPage({super.key, required this.complaintId});

  /// Complaint number to show.
  final int complaintId;

  @override
  ConsumerState<ComplaintDetailPage> createState() => _ComplaintDetailPageState();
}

class _ComplaintDetailPageState extends ConsumerState<ComplaintDetailPage> {
  bool _reopening = false;

  Future<void> _reopen() async {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final String? reason = await showDialog<String>(
      context: context,
      builder: (BuildContext context) => _ReopenDialog(l10n: l10n),
    );
    if (reason == null || !mounted) {
      return;
    }

    setState(() => _reopening = true);
    final ScaffoldMessengerState messenger = ScaffoldMessenger.of(context);
    try {
      await ref
          .read(communityApiProvider)
          .reopen(widget.complaintId, reason);
      messenger.showSnackBar(SnackBar(content: Text(l10n.reopenDone)));
      ref.invalidate(complaintTimelineProvider(widget.complaintId));
    } on Object catch (error) {
      messenger.showSnackBar(
        SnackBar(content: Text(localizedApiError(l10n, error))),
      );
    } finally {
      if (mounted) {
        setState(() => _reopening = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final ThemeData theme = Theme.of(context);
    final AsyncValue<ComplaintTimeline> timeline = ref.watch(
      complaintTimelineProvider(widget.complaintId),
    );

    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.complaintDetailTitle(widget.complaintId)),
      ),
      body: SafeArea(
        child: timeline.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (Object error, StackTrace _) => Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Text(
                localizedApiError(l10n, error),
                textAlign: TextAlign.center,
              ),
            ),
          ),
          data: (ComplaintTimeline data) => ListView(
            padding: const EdgeInsets.all(20),
            children: <Widget>[
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: <Widget>[
                  Chip(label: Text(categoryLabel(l10n, data.category))),
                  Chip(
                    key: const Key('detail_status'),
                    label: Text(statusLabel(l10n, data.status)),
                    backgroundColor: data.status.isOpen
                        ? theme.colorScheme.primaryContainer
                        : theme.colorScheme.tertiaryContainer,
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Text(
                l10n.affectedCount(data.affectedCount),
                style: theme.textTheme.bodyMedium,
              ),
              if (data.beforePhotoUrls.isNotEmpty) ...<Widget>[
                const SizedBox(height: 16),
                Text(l10n.beforePhotoLabel, style: theme.textTheme.titleSmall),
                const SizedBox(height: 8),
                _PhotoRow(urls: data.beforePhotoUrls),
              ],
              if (data.afterPhotoUrl != null) ...<Widget>[
                const SizedBox(height: 16),
                Text(l10n.afterPhotoLabel, style: theme.textTheme.titleSmall),
                const SizedBox(height: 8),
                _PhotoRow(urls: <String>[data.afterPhotoUrl!]),
              ],
              const SizedBox(height: 24),
              Text(
                l10n.timelineTitle,
                style: theme.textTheme.titleMedium?.copyWith(
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 8),
              if (data.items.isEmpty)
                Text(l10n.timelineWaiting, style: theme.textTheme.bodyMedium)
              else
                for (int index = 0; index < data.items.length; index++)
                  _TimelineTile(
                    key: Key('timeline_entry_$index'),
                    entry: data.items[index],
                    isLast: index == data.items.length - 1,
                  ),
              if (data.status == ComplaintState.resolved) ...<Widget>[
                const SizedBox(height: 24),
                OutlinedButton.icon(
                  key: const Key('reopen_button'),
                  onPressed: _reopening ? null : _reopen,
                  icon: const Icon(Icons.refresh),
                  label: Text(l10n.reopenButton),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

/// A horizontal strip of photo thumbnails.
class _PhotoRow extends StatelessWidget {
  const _PhotoRow({required this.urls});

  final List<String> urls;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 110,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        itemCount: urls.length,
        separatorBuilder: (_, int __) => const SizedBox(width: 8),
        itemBuilder: (BuildContext context, int index) => ClipRRect(
          borderRadius: BorderRadius.circular(10),
          child: Image.network(
            urls[index],
            width: 140,
            height: 110,
            fit: BoxFit.cover,
            errorBuilder: (BuildContext context, Object error, StackTrace? _) =>
                const ColoredBox(
                  color: Color(0xFFE8E8E8),
                  child: SizedBox(
                    width: 140,
                    height: 110,
                    child: Icon(Icons.image_not_supported_outlined),
                  ),
                ),
          ),
        ),
      ),
    );
  }
}

/// One row of the timeline: what happened, when, and the reason if there is one.
class _TimelineTile extends StatelessWidget {
  const _TimelineTile({super.key, required this.entry, required this.isLast});

  final TimelineEntry entry;
  final bool isLast;

  @override
  Widget build(BuildContext context) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final ThemeData theme = Theme.of(context);

    return IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Column(
            children: <Widget>[
              Icon(Icons.circle, size: 12, color: theme.colorScheme.primary),
              if (!isLast)
                Expanded(
                  child: Container(width: 2, color: theme.colorScheme.outlineVariant),
                ),
            ],
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Padding(
              padding: const EdgeInsets.only(bottom: 16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    eventDetail(l10n, entry),
                    style: theme.textTheme.bodyLarge?.copyWith(
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  if (entry.note != null && entry.note!.isNotEmpty)
                    Text(entry.note!, style: theme.textTheme.bodyMedium),
                  Text(
                    shortDate(entry.createdAt),
                    style: theme.textTheme.labelSmall?.copyWith(
                      color: theme.colorScheme.onSurfaceVariant,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Asks the citizen why the problem is still there.
class _ReopenDialog extends StatefulWidget {
  const _ReopenDialog({required this.l10n});

  final AppLocalizations l10n;

  @override
  State<_ReopenDialog> createState() => _ReopenDialogState();
}

class _ReopenDialogState extends State<_ReopenDialog> {
  final TextEditingController _controller = TextEditingController();
  String? _error;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  void _submit() {
    final String value = _controller.text.trim();
    if (value.length < 3) {
      setState(() => _error = widget.l10n.reopenTooShort);
      return;
    }
    Navigator.of(context).pop(value);
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(widget.l10n.reopenTitle),
      content: TextField(
        key: const Key('reopen_reason'),
        controller: _controller,
        autofocus: true,
        maxLength: 500,
        minLines: 2,
        maxLines: 4,
        decoration: InputDecoration(
          hintText: widget.l10n.reopenHint,
          errorText: _error,
        ),
      ),
      actions: <Widget>[
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: Text(widget.l10n.cancelLabel),
        ),
        FilledButton(
          key: const Key('reopen_submit'),
          onPressed: _submit,
          child: Text(widget.l10n.reopenSubmit),
        ),
      ],
    );
  }
}
