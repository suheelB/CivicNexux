import 'package:civic_nexus/core/community/community_api.dart';
import 'package:civic_nexus/core/community/community_models.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/design/aurora.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/components/civic_states.dart';
import 'package:civic_nexus/design/tokens.dart';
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
    final CivicColors colors = CivicThemeColors.of(context);
    final AsyncValue<ComplaintTimeline> timeline = ref.watch(
      complaintTimelineProvider(widget.complaintId),
    );

    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.complaintDetailTitle(widget.complaintId)),
      ),
      body: AuroraBackground(
        intensity: 0.7,
        child: SafeArea(
          top: false,
          child: timeline.when(
            loading: () => const Center(
              child: Padding(
                padding: EdgeInsets.all(CivicSpace.xl),
                child: CivicSkeletonList(),
              ),
            ),
            error: (Object error, StackTrace _) => CivicErrorState(
              message: localizedApiError(l10n, error),
              retryLabel: l10n.retryLabel,
              onRetry: () => ref.invalidate(
                complaintTimelineProvider(widget.complaintId),
              ),
            ),
            data: (ComplaintTimeline data) => ListView(
              padding: const EdgeInsets.fromLTRB(
                CivicSpace.xl,
                CivicSpace.m,
                CivicSpace.xl,
                CivicSpace.xxl,
              ),
              children: <Widget>[
                Container(
                  padding: const EdgeInsets.all(CivicSpace.l),
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                      colors: <Color>[
                        colors.accent.withValues(alpha: 0.45),
                        colors.surfaceRaised,
                      ],
                    ),
                    borderRadius: CivicRadius.lgAll,
                    border: Border.all(color: colors.border),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: <Widget>[
                      Text(
                        categoryLabel(l10n, data.category),
                        style: TextStyle(
                          fontFamily: 'CivicSans',
                          fontFamilyFallback: const <String>['CivicSansKn'],
                          fontSize: 24,
                          height: 1.25,
                          fontWeight: FontWeight.w700,
                          letterSpacing: -0.4,
                          color: colors.textPrimary,
                        ),
                      ),
                      const SizedBox(height: CivicSpace.s),
                      Wrap(
                        spacing: CivicSpace.s,
                        runSpacing: CivicSpace.s,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: <Widget>[
                          Container(
                            key: const Key('detail_status'),
                            padding: const EdgeInsets.symmetric(
                              horizontal: CivicSpace.m,
                              vertical: CivicSpace.xs + 1,
                            ),
                            decoration: BoxDecoration(
                              color: data.status.isOpen
                                  ? colors.accentText.withValues(alpha: 0.16)
                                  : colors.success.withValues(alpha: 0.14),
                              borderRadius: CivicRadius.full,
                              border: Border.all(
                                color: data.status.isOpen
                                    ? colors.accentText.withValues(alpha: 0.5)
                                    : colors.success.withValues(alpha: 0.5),
                              ),
                            ),
                            child: Text(
                              statusLabel(l10n, data.status),
                              style: TextStyle(
                                fontFamily: 'CivicSans',
                                fontFamilyFallback: const <String>[
                                  'CivicSansKn',
                                ],
                                fontSize: 12,
                                height: 1.4,
                                fontWeight: FontWeight.w600,
                                color: data.status.isOpen
                                    ? colors.accentText
                                    : colors.success,
                              ),
                            ),
                          ),
                          Text(
                            l10n.affectedCount(data.affectedCount),
                            style: TextStyle(
                              fontFamily: 'CivicSans',
                              fontFamilyFallback: const <String>[
                                'CivicSansKn',
                              ],
                              fontSize: 12,
                              height: 1.4,
                              color: colors.textSecondary,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
                if (data.beforePhotoUrls.isNotEmpty) ...<Widget>[
                  const SizedBox(height: CivicSpace.xl),
                  Text(
                    l10n.beforePhotoLabel,
                    style: TextStyle(
                      fontFamily: 'CivicSans',
                      fontFamilyFallback: const <String>['CivicSansKn'],
                      fontSize: 14,
                      height: 1.4,
                      fontWeight: FontWeight.w600,
                      color: colors.textPrimary,
                    ),
                  ),
                  const SizedBox(height: CivicSpace.s),
                  _PhotoRow(urls: data.beforePhotoUrls),
                ],
                if (data.afterPhotoUrl != null) ...<Widget>[
                  const SizedBox(height: CivicSpace.l),
                  Text(
                    l10n.afterPhotoLabel,
                    style: TextStyle(
                      fontFamily: 'CivicSans',
                      fontFamilyFallback: const <String>['CivicSansKn'],
                      fontSize: 14,
                      height: 1.4,
                      fontWeight: FontWeight.w600,
                      color: colors.textPrimary,
                    ),
                  ),
                  const SizedBox(height: CivicSpace.s),
                  _PhotoRow(urls: <String>[data.afterPhotoUrl!]),
                ],
                const SizedBox(height: CivicSpace.xl),
                Text(
                  l10n.timelineTitle,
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
                if (data.items.isEmpty)
                  Text(
                    l10n.timelineWaiting,
                    style: TextStyle(
                      fontFamily: 'CivicSans',
                      fontFamilyFallback: const <String>['CivicSansKn'],
                      fontSize: 14,
                      height: 1.5,
                      color: colors.textSecondary,
                    ),
                  )
                else
                  Container(
                    padding: const EdgeInsets.fromLTRB(
                      CivicSpace.m,
                      CivicSpace.l,
                      CivicSpace.m,
                      CivicSpace.xs,
                    ),
                    decoration: BoxDecoration(
                      color: colors.surface.withValues(alpha: 0.72),
                      borderRadius: CivicRadius.lgAll,
                      border: Border.all(color: colors.border),
                    ),
                    child: Column(
                      children: <Widget>[
                        for (int index = 0; index < data.items.length; index++)
                          _TimelineTile(
                            key: Key('timeline_entry_$index'),
                            entry: data.items[index],
                            isLast: index == data.items.length - 1,
                          ),
                      ],
                    ),
                  ),
                if (data.status == ComplaintState.resolved) ...<Widget>[
                  const SizedBox(height: CivicSpace.xl),
                  OutlinedButton.icon(
                    key: const Key('reopen_button'),
                    onPressed: _reopening ? null : _reopen,
                    icon: const Icon(Icons.refresh, size: 18),
                    label: Text(l10n.reopenButton),
                  ),
                ],
              ],
            ),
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
    final CivicColors colors = CivicThemeColors.of(context);
    return SizedBox(
      height: 128,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        itemCount: urls.length,
        separatorBuilder: (_, int __) => const SizedBox(width: CivicSpace.s),
        itemBuilder: (BuildContext context, int index) => ClipRRect(
          borderRadius: CivicRadius.mdAll,
          child: Image.network(
            urls[index],
            width: 156,
            height: 128,
            fit: BoxFit.cover,
            errorBuilder:
                (BuildContext context, Object error, StackTrace? _) =>
                    Container(
                      width: 156,
                      height: 128,
                      color: colors.surfaceRaised,
                      child: Center(
                        child: CivicIcon(
                          CivicGlyph.camera,
                          size: 24,
                          color: colors.textSecondary,
                        ),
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
  const _TimelineTile({
    super.key,
    required this.entry,
    required this.isLast,
  });

  final TimelineEntry entry;
  final bool isLast;

  @override
  Widget build(BuildContext context) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final CivicColors colors = CivicThemeColors.of(context);

    return IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Column(
            children: <Widget>[
              Container(
                width: 11,
                height: 11,
                decoration: BoxDecoration(
                  color: isLast ? colors.accentText : colors.surface,
                  shape: BoxShape.circle,
                  border: Border.all(
                    color: isLast ? colors.accentText : colors.border,
                    width: 1.5,
                  ),
                  boxShadow: isLast
                      ? <BoxShadow>[
                          BoxShadow(color: colors.glow, blurRadius: 10),
                        ]
                      : null,
                ),
              ),
              if (!isLast)
                Expanded(
                  child: Container(width: 1.5, color: colors.border),
                ),
            ],
          ),
          const SizedBox(width: CivicSpace.m),
          Expanded(
            child: Padding(
              padding: const EdgeInsets.only(bottom: CivicSpace.l),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    eventDetail(l10n, entry),
                    style: TextStyle(
                      fontFamily: 'CivicSans',
                      fontFamilyFallback: const <String>['CivicSansKn'],
                      fontSize: 15,
                      height: 1.45,
                      fontWeight: FontWeight.w600,
                      color: colors.textPrimary,
                    ),
                  ),
                  if (entry.note != null && entry.note!.isNotEmpty)
                    Padding(
                      padding: const EdgeInsets.only(top: 2),
                      child: Text(
                        entry.note!,
                        style: TextStyle(
                          fontFamily: 'CivicSans',
                          fontFamilyFallback: const <String>['CivicSansKn'],
                          fontSize: 13,
                          height: 1.5,
                          color: colors.textSecondary,
                        ),
                      ),
                    ),
                  const SizedBox(height: 2),
                  Text(
                    shortDate(entry.createdAt),
                    style: TextStyle(
                      fontFamily: 'CivicMono',
                      fontSize: 10,
                      height: 1.5,
                      letterSpacing: 0.3,
                      color: colors.textSecondary,
                      fontFeatures: const <FontFeature>[
                        FontFeature.tabularFigures(),
                      ],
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
