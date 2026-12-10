import 'package:civic_nexus/design/components/civic_button.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/motion.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/design/ward_motif.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show Theme;

/// A loading placeholder block. The pulse is a single ambient animation; with
/// reduce motion on, it stays a static tonal block.
class CivicSkeleton extends StatefulWidget {
  const CivicSkeleton({
    super.key,
    this.height = 16,
    this.width,
    this.radius = CivicRadius.sm,
  });

  final double height;
  final double? width;
  final double radius;

  @override
  State<CivicSkeleton> createState() => _CivicSkeletonState();
}

class _CivicSkeletonState extends State<CivicSkeleton>
    with SingleTickerProviderStateMixin {
  late final AnimationController _pulse = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1400),
    lowerBound: 0.35,
    upperBound: 0.75,
    value: 0.55,
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (CivicMotionScope.of(context).animate) {
      if (!_pulse.isAnimating) {
        _pulse.repeat(reverse: true);
      }
    } else {
      _pulse.stop();
      _pulse.value = 0.55;
    }
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return ExcludeSemantics(
      child: AnimatedBuilder(
        animation: _pulse,
        builder: (BuildContext context, Widget? child) {
          return Container(
            height: widget.height,
            width: widget.width,
            decoration: BoxDecoration(
              color: colors.surfaceRaised.withValues(alpha: _pulse.value),
              borderRadius: BorderRadius.circular(widget.radius),
            ),
          );
        },
      ),
    );
  }
}

/// A skeleton list shaped like complaint cards, so the layout does not jump
/// when data lands.
class CivicSkeletonList extends StatelessWidget {
  const CivicSkeletonList({super.key, this.count = 3});

  final int count;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: <Widget>[
        for (int i = 0; i < count; i++) ...<Widget>[
          CivicPanel(
            lifted: true,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: const <Widget>[
                CivicSkeleton(height: 12, width: 96),
                SizedBox(height: CivicSpace.m),
                CivicSkeleton(height: 16, width: 180),
                SizedBox(height: CivicSpace.s),
                CivicSkeleton(height: 12, width: 128),
              ],
            ),
          ),
          if (i < count - 1) const SizedBox(height: CivicSpace.m),
        ],
      ],
    );
  }
}

/// Empty state: the ward motif, a plain sentence and, when there is one, the
/// next useful action.
class CivicEmptyState extends StatelessWidget {
  const CivicEmptyState({
    super.key,
    required this.title,
    this.body,
    this.actionLabel,
    this.onAction,
    this.glyph = CivicGlyph.grid,
  });

  final String title;
  final String? body;
  final String? actionLabel;
  final VoidCallback? onAction;
  final CivicGlyph glyph;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Stack(
      children: <Widget>[
        Positioned.fill(child: WardMotif(opacity: 0.07, highlightOpacity: 0.16)),
        Padding(
          padding: const EdgeInsets.all(CivicSpace.xl),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              CivicIcon(glyph, size: 30, color: colors.textSecondary),
              const SizedBox(height: CivicSpace.l),
              Text(title, style: Theme.of(context).textTheme.titleLarge),
              if (body != null) ...<Widget>[
                const SizedBox(height: CivicSpace.s),
                Text(
                  body!,
                  style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                    color: colors.textSecondary,
                  ),
                ),
              ],
              if (actionLabel != null) ...<Widget>[
                const SizedBox(height: CivicSpace.l),
                CivicButton(
                  label: actionLabel!,
                  variant: CivicButtonVariant.secondary,
                  expand: false,
                  onPressed: onAction,
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }
}

/// Error state: what happened, and the one action that fixes it.
class CivicErrorState extends StatelessWidget {
  const CivicErrorState({
    super.key,
    required this.message,
    required this.retryLabel,
    required this.onRetry,
  });

  final String message;
  final String retryLabel;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Padding(
      padding: const EdgeInsets.all(CivicSpace.xl),
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          CivicIcon(CivicGlyph.warning, size: 28, color: colors.danger),
          const SizedBox(height: CivicSpace.l),
          Text(message, style: Theme.of(context).textTheme.bodyLarge),
          const SizedBox(height: CivicSpace.l),
          CivicButton(
            label: retryLabel,
            variant: CivicButtonVariant.secondary,
            icon: CivicGlyph.clock,
            expand: false,
            onPressed: onRetry,
          ),
        ],
      ),
    );
  }
}
