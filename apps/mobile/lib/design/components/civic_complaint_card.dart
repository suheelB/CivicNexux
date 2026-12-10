import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:material_ui/material_ui.dart';

/// Tone of the status rail on a complaint card.
enum CivicStatusTone { active, waiting, resolved, rejected }

/// One complaint in a list.
///
/// Information order matches how a citizen reads it outdoors: ID (mono), ward,
/// what it is, where it stands, and how long it has left. The left rail carries
/// status; the SLA row turns to the danger tone as the deadline approaches.
///
/// Swiping right upvotes ("I have this problem too"), swiping left reopens. The
/// card never disappears: the action is confirmed by the caller.
class CivicComplaintCard extends StatelessWidget {
  const CivicComplaintCard({
    super.key,
    required this.complaintId,
    required this.title,
    required this.statusLabel,
    this.wardLabel,
    this.thumbnail,
    this.slaLabel,
    this.slaProgress,
    this.tone = CivicStatusTone.active,
    this.onTap,
    this.onUpvote,
    this.onReopen,
    this.semanticLabel,
  });

  /// Human-facing ID, already formatted (for example `DVG-1041`).
  final String complaintId;

  /// Category name in the active language.
  final String title;

  /// Status name in the active language.
  final String statusLabel;
  final String? wardLabel;
  final Widget? thumbnail;

  /// e.g. "Due in 6 h" / "3 days late", already localised.
  final String? slaLabel;

  /// 0..1 through the SLA window; >= 0.8 shows the danger tone.
  final double? slaProgress;
  final CivicStatusTone tone;
  final VoidCallback? onTap;
  final VoidCallback? onUpvote;
  final VoidCallback? onReopen;
  final String? semanticLabel;

  Color _railColor(CivicColors colors) => switch (tone) {
    CivicStatusTone.active => colors.accent,
    CivicStatusTone.waiting => colors.warning,
    CivicStatusTone.resolved => colors.success,
    CivicStatusTone.rejected => colors.danger,
  };

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final Color rail = _railColor(colors);
    final double sla = (slaProgress ?? 0).clamp(0.0, 1.0);
    final bool urgent = sla >= 0.8;

    final Widget card = Semantics(
      button: onTap != null,
      label: semanticLabel ??
          '$complaintId, $title, $statusLabel'
              '${wardLabel == null ? '' : ', $wardLabel'}'
              '${slaLabel == null ? '' : ', $slaLabel'}',
      excludeSemantics: true,
      child: GestureDetector(
        onTap: onTap,
        child: Container(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: <Color>[
                colors.surfaceRaised.withValues(alpha: 0.92),
                colors.surface,
              ],
            ),
            borderRadius: CivicRadius.lgAll,
            border: Border.all(
              color: colors.border,
              width: CivicElevation.hairline,
            ),
          ),
          child: IntrinsicHeight(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: <Widget>[
                Container(
                  width: 3,
                  decoration: BoxDecoration(
                    color: rail,
                    borderRadius: const BorderRadius.only(
                      topLeft: Radius.circular(CivicRadius.lg),
                      bottomLeft: Radius.circular(CivicRadius.lg),
                    ),
                  ),
                ),
                Expanded(
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(
                      CivicSpace.m,
                      CivicSpace.m,
                      CivicSpace.m,
                      CivicSpace.m,
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: <Widget>[
                        Row(
                          children: <Widget>[
                            Text(
                              complaintId,
                              style: TextStyle(
                                fontFamily: 'CivicMono',
                                fontSize: 12,
                                height: 1.4,
                                letterSpacing: 0.6,
                                fontWeight: FontWeight.w500,
                                color: colors.textSecondary,
                                fontFeatures: const <FontFeature>[
                                  FontFeature.tabularFigures(),
                                ],
                              ),
                            ),
                            const Spacer(),
                            if (wardLabel != null)
                              WardBadge(label: wardLabel!),
                          ],
                        ),
                        const SizedBox(height: CivicSpace.s),
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: <Widget>[
                            if (thumbnail != null) ...<Widget>[
                              ClipRRect(
                                borderRadius: CivicRadius.smAll,
                                child: SizedBox(
                                  width: 56,
                                  height: 56,
                                  child: thumbnail,
                                ),
                              ),
                              const SizedBox(width: CivicSpace.m),
                            ],
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: <Widget>[
                                  Text(
                                    title,
                                    maxLines: 2,
                                    overflow: TextOverflow.ellipsis,
                                    style: Theme.of(context)
                                        .textTheme
                                        .titleMedium
                                        ?.copyWith(fontSize: 16),
                                  ),
                                  const SizedBox(height: 2),
                                  Text(
                                    statusLabel,
                                    maxLines: 2,
                                    overflow: TextOverflow.ellipsis,
                                    style: TextStyle(
                                      fontFamily: 'CivicSans',
                                      fontFamilyFallback: const <String>[
                                        'CivicSansKn',
                                      ],
                                      fontSize: 13,
                                      height: 1.45,
                                      color: colors.textSecondary,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                        if (slaLabel != null) ...<Widget>[
                          const SizedBox(height: CivicSpace.m),
                          Row(
                            children: <Widget>[
                              CivicIcon(
                                CivicGlyph.clock,
                                size: 14,
                                color: urgent ? colors.danger : colors.textSecondary,
                              ),
                              const SizedBox(width: CivicSpace.xs + 2),
                              Text(
                                slaLabel!,
                                style: TextStyle(
                                  fontFamily: 'CivicSans',
                                  fontFamilyFallback: const <String>['CivicSansKn'],
                                  fontSize: 12,
                                  height: 1.4,
                                  fontWeight:
                                      urgent ? FontWeight.w600 : FontWeight.w400,
                                  color: urgent
                                      ? colors.danger
                                      : colors.textSecondary,
                                ),
                              ),
                            ],
                          ),
                          // A progress bar is only drawn when there is a real
                          // window to show; a bare date gets no empty track.
                          if (slaProgress != null) ...<Widget>[
                            const SizedBox(height: CivicSpace.s),
                            ClipRRect(
                              borderRadius: BorderRadius.circular(2),
                              child: LinearProgressIndicator(
                                value: sla,
                                minHeight: 3,
                                backgroundColor: colors.border,
                                valueColor: AlwaysStoppedAnimation<Color>(
                                  urgent ? colors.danger : rail,
                                ),
                              ),
                            ),
                          ],
                        ],
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );

    if (onUpvote == null && onReopen == null) {
      return card;
    }

    return Dismissible(
      key: ValueKey<String>('complaint-$complaintId'),
      background: _SwipeHint(
        alignment: Alignment.centerLeft,
        glyph: CivicGlyph.check,
        color: colors.accent,
        label: null,
      ),
      secondaryBackground: _SwipeHint(
        alignment: Alignment.centerRight,
        glyph: CivicGlyph.clock,
        color: colors.warning,
        label: null,
      ),
      confirmDismiss: (DismissDirection direction) async {
        if (direction == DismissDirection.startToEnd) {
          onUpvote?.call();
        } else {
          onReopen?.call();
        }
        // The list owns the data: never remove the row optimistically.
        return false;
      },
      child: card,
    );
  }
}

class _SwipeHint extends StatelessWidget {
  const _SwipeHint({
    required this.alignment,
    required this.glyph,
    required this.color,
    required this.label,
  });

  final Alignment alignment;
  final CivicGlyph glyph;
  final Color color;
  final String? label;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Container(
      alignment: alignment,
      padding: const EdgeInsets.symmetric(horizontal: CivicSpace.xl),
      decoration: BoxDecoration(
        color: colors.surfaceRaised,
        borderRadius: CivicRadius.lgAll,
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          CivicIcon(glyph, size: 20, color: color),
          if (label != null) ...<Widget>[
            const SizedBox(width: CivicSpace.s),
            Text(
              label!,
              style: TextStyle(
                fontFamily: 'CivicSans',
                fontFamilyFallback: const <String>['CivicSansKn'],
                fontSize: 13,
                height: 1.45,
                fontWeight: FontWeight.w600,
                color: color,
              ),
            ),
          ],
        ],
      ),
    );
  }
}
