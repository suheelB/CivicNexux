import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/motion.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:flutter/widgets.dart';

/// Four-step severity meter.
///
/// Each step is a distinct marker shape (circle, diamond, triangle, bar) so the
/// level is readable without colour. The numeric score is tabular mono. When the
/// level or score first arrives the fill animates once, then stays still.
class CivicSeverityMeter extends StatefulWidget {
  const CivicSeverityMeter({
    super.key,
    required this.severity,
    this.score,
    this.label,
    this.semanticLabel,
  });

  final Severity severity;

  /// 0-100 decision-support score, shown in mono when present.
  final int? score;

  /// Localised level name (Low / Medium / High / Critical).
  final String? label;
  final String? semanticLabel;

  @override
  State<CivicSeverityMeter> createState() => _CivicSeverityMeterState();
}

class _CivicSeverityMeterState extends State<CivicSeverityMeter>
    with SingleTickerProviderStateMixin {
  late final AnimationController _fill = AnimationController(
    vsync: this,
    duration: CivicDuration.slow,
  );
  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) {
      return;
    }
    _started = true;
    if (CivicMotionScope.of(context).animate) {
      _fill.forward(from: 0);
    } else {
      _fill.value = 1;
    }
  }

  @override
  void didUpdateWidget(CivicSeverityMeter oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.severity != widget.severity &&
        CivicMotionScope.of(context).animate) {
      _fill.forward(from: 0);
    }
  }

  @override
  void dispose() {
    _fill.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final int active = widget.severity.index;
    final Color tone = colors.severity(widget.severity);

    return Semantics(
      label: widget.semanticLabel ??
          <String>[
            if (widget.label != null) widget.label!,
            if (widget.score != null) '${widget.score}/100',
          ].join(', '),
      excludeSemantics: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              for (int i = 0; i < Severity.values.length; i++) ...<Widget>[
                Expanded(
                  child: _Segment(
                    severity: Severity.values[i],
                    filled: i <= active,
                    progress: _fill,
                    colors: colors,
                  ),
                ),
                if (i < Severity.values.length - 1)
                  const SizedBox(width: CivicSpace.xs),
              ],
            ],
          ),
          const SizedBox(height: CivicSpace.s),
          Row(
            children: <Widget>[
              SeverityMarker(
                severity: widget.severity,
                color: tone,
                size: 11,
              ),
              const SizedBox(width: CivicSpace.s),
              if (widget.label != null)
                Expanded(
                  child: Text(
                    widget.label!,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontFamily: 'CivicSans',
                      fontFamilyFallback: const <String>['CivicSansKn'],
                      fontSize: 13,
                      height: 1.45,
                      fontWeight: FontWeight.w600,
                      color: tone,
                    ),
                  ),
                )
              else
                const Spacer(),
              if (widget.score != null)
                Text(
                  widget.score!.toString().padLeft(2, '0'),
                  style: TextStyle(
                    fontFamily: 'CivicMono',
                    fontSize: 14,
                    height: 1.3,
                    letterSpacing: 0.5,
                    fontWeight: FontWeight.w500,
                    color: colors.textPrimary,
                    fontFeatures: const <FontFeature>[
                      FontFeature.tabularFigures(),
                    ],
                  ),
                ),
              if (widget.score != null)
                Text(
                  '/100',
                  style: TextStyle(
                    fontFamily: 'CivicMono',
                    fontSize: 11,
                    height: 1.3,
                    color: colors.textSecondary,
                    fontFeatures: const <FontFeature>[
                      FontFeature.tabularFigures(),
                    ],
                  ),
                ),
            ],
          ),
        ],
      ),
    );
  }
}

class _Segment extends StatelessWidget {
  const _Segment({
    required this.severity,
    required this.filled,
    required this.progress,
    required this.colors,
  });

  final Severity severity;
  final bool filled;
  final Animation<double> progress;
  final CivicColors colors;

  @override
  Widget build(BuildContext context) {
    final Color tone = colors.severity(severity);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        SizedBox(
          height: 10,
          child: Align(
            alignment: Alignment.centerLeft,
            child: SeverityMarker(
              severity: severity,
              color: filled ? tone : colors.border,
              size: 10,
            ),
          ),
        ),
        const SizedBox(height: CivicSpace.xs + 1),
        AnimatedBuilder(
          animation: progress,
          builder: (BuildContext context, Widget? child) {
            // Later segments arrive slightly after earlier ones.
            final double start = severity.index * 0.14;
            final double t = ((progress.value - start) / 0.7).clamp(0.0, 1.0);
            final double scale = filled ? Curves.easeOutCubic.transform(t) : 0;
            return Stack(
              children: <Widget>[
                Container(
                  height: 6,
                  decoration: BoxDecoration(
                    color: colors.border,
                    borderRadius: BorderRadius.circular(3),
                  ),
                ),
                FractionallySizedBox(
                  widthFactor: scale,
                  child: Container(
                    height: 6,
                    decoration: BoxDecoration(
                      color: tone,
                      borderRadius: BorderRadius.circular(3),
                    ),
                  ),
                ),
              ],
            );
          },
        ),
      ],
    );
  }
}

/// Compact severity chip: marker plus level name plus optional mono score.
class CivicSeverityChip extends StatelessWidget {
  const CivicSeverityChip({
    super.key,
    required this.severity,
    required this.label,
    this.score,
  });

  final Severity severity;
  final String label;
  final int? score;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final Color tone = colors.severity(severity);
    return Container(
      padding: const EdgeInsets.symmetric(
        horizontal: CivicSpace.s + 2,
        vertical: CivicSpace.xs + 1,
      ),
      decoration: BoxDecoration(
        color: colors.surface,
        borderRadius: CivicRadius.full,
        border: Border.all(color: tone.withValues(alpha: 0.55)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          SeverityMarker(severity: severity, color: tone, size: 9),
          const SizedBox(width: CivicSpace.s - 2),
          Text(
            label,
            style: TextStyle(
              fontFamily: 'CivicSans',
              fontFamilyFallback: const <String>['CivicSansKn'],
              fontSize: 12,
              height: 1.4,
              fontWeight: FontWeight.w600,
              color: tone,
            ),
          ),
          if (score != null) ...<Widget>[
            const SizedBox(width: CivicSpace.s - 2),
            Text(
              '$score',
              style: TextStyle(
                fontFamily: 'CivicMono',
                fontSize: 12,
                height: 1.4,
                fontWeight: FontWeight.w500,
                color: colors.textSecondary,
                fontFeatures: const <FontFeature>[FontFeature.tabularFigures()],
              ),
            ),
          ],
        ],
      ),
    );
  }
}
