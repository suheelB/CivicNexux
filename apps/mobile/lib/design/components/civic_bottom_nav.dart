import 'dart:ui' show ImageFilter;

import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/motion.dart';
import 'package:civic_nexus/design/theme.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:flutter/widgets.dart';

/// One destination in the bottom bar.
class CivicNavItem {
  const CivicNavItem({required this.label, required this.glyph});

  final String label;
  final CivicGlyph glyph;
}

/// Floating navigation: four destinations plus a raised centre Report action.
///
/// Glass appears here and in sheets only. When "lite effects" is on, the blur is
/// replaced by an opaque raised surface, which is cheaper on a 2 GB phone.
class CivicBottomNav extends StatelessWidget {
  const CivicBottomNav({
    super.key,
    required this.items,
    required this.selectedIndex,
    required this.onSelected,
    required this.onReport,
    required this.reportLabel,
    this.reportSemanticLabel,
  });

  /// Exactly four destinations.
  final List<CivicNavItem> items;
  final int selectedIndex;
  final ValueChanged<int> onSelected;

  /// The centre action: always "report a problem".
  final VoidCallback onReport;
  final String reportLabel;
  final String? reportSemanticLabel;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final bool lite = CivicEffectsScope.of(context).lite;
    final bool animate = CivicMotionScope.of(context).animate;

    final Widget bar = Container(
      height: 64,
      decoration: BoxDecoration(
        color: lite ? colors.surfaceRaised : colors.surface.withValues(alpha: 0.72),
        borderRadius: CivicRadius.full,
        border: Border.all(
          color: colors.border,
          width: CivicElevation.hairline,
        ),
      ),
      child: LayoutBuilder(
        builder: (BuildContext context, BoxConstraints constraints) {
          // The centre gap holds the raised action; the label lives inside the
          // bar under it so it never collides with the four destinations.
          const double centre = 104;
          final double side = (constraints.maxWidth - centre) / 4;
          return Stack(
            children: <Widget>[
              // Sliding indicator sits behind the selected destination.
              AnimatedPositioned(
                duration: animate ? CivicDuration.base : Duration.zero,
                curve: CivicCurves.emphasised,
                left: side * selectedIndex + side * 0.18,
                width: side * 0.64,
                top: 10,
                height: 44,
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    color: colors.accent.withValues(alpha: 0.14),
                    borderRadius: CivicRadius.full,
                  ),
                ),
              ),
              Row(
                children: <Widget>[
                  for (int i = 0; i < 2; i++) _item(context, i, side),
                  const SizedBox(width: centre),
                  for (int i = 2; i < 4; i++) _item(context, i, side),
                ],
              ),
            ],
          );
        },
      ),
    );

    final Widget floated = Container(
      margin: const EdgeInsets.fromLTRB(
        CivicSpace.l,
        0,
        CivicSpace.l,
        CivicSpace.m,
      ),
      child: ClipRRect(
        borderRadius: CivicRadius.full,
        child: lite
            ? bar
            : BackdropFilter(
                filter: ImageFilter.blur(sigmaX: 14, sigmaY: 14),
                child: bar,
              ),
      ),
    );

    return SizedBox(
      height: 64 + CivicSpace.m + 26,
      child: Stack(
        clipBehavior: Clip.none,
        alignment: Alignment.topCenter,
        children: <Widget>[
          floated,
          Positioned(
            top: -22,
            child: _ReportButton(
              semanticLabel: reportSemanticLabel ?? reportLabel,
              onPressed: onReport,
            ),
          ),
          Positioned(
            left: 0,
            right: 0,
            bottom: 7,
            child: Center(
              child: SizedBox(
                width: 104,
                child: Text(
                  reportLabel,
                  maxLines: 1,
                  textAlign: TextAlign.center,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontFamily: 'CivicSans',
                    fontFamilyFallback: const <String>['CivicSansKn'],
                    fontSize: 10,
                    height: 1.4,
                    fontWeight: FontWeight.w600,
                    color: colors.textPrimary,
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _item(BuildContext context, int index, double width) {
    final CivicNavItem item = items[index];
    final CivicColors colors = CivicThemeColors.of(context);
    final bool selected = index == selectedIndex;
    return SizedBox(
      width: width,
      height: 64,
      child: Semantics(
        button: true,
        selected: selected,
        label: item.label,
        child: GestureDetector(
          behavior: HitTestBehavior.opaque,
          onTap: () {
            if (index == selectedIndex) {
              return;
            }
            hapticTick();
            onSelected(index);
          },
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: <Widget>[
              CivicIcon(
                item.glyph,
                size: 21,
                color: selected ? colors.accentText : colors.textSecondary,
                strokeWidth: selected ? 2 : 1.75,
              ),
              const SizedBox(height: 3),
              Text(
                item.label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontFamily: 'CivicSans',
                  fontFamilyFallback: const <String>['CivicSansKn'],
                  fontSize: 10,
                  height: 1.4,
                  fontWeight: selected ? FontWeight.w600 : FontWeight.w400,
                  color: selected ? colors.accentText : colors.textSecondary,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _ReportButton extends StatelessWidget {
  const _ReportButton({
    required this.semanticLabel,
    required this.onPressed,
  });

  final String semanticLabel;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Semantics(
      button: true,
      label: semanticLabel,
      child: GestureDetector(
        onTap: () {
          hapticSubmit();
          onPressed();
        },
        child: Column(
          children: <Widget>[
            Container(
              width: 60,
              height: 60,
              decoration: BoxDecoration(
                color: colors.accent,
                shape: BoxShape.circle,
                border: Border.all(
                  color: colors.bg,
                  width: 3,
                ),
                // The single glowing element on a screen that uses this nav.
                boxShadow: <BoxShadow>[
                  BoxShadow(color: colors.glow, blurRadius: 18),
                ],
              ),
              child: Center(
                child: CivicIcon(
                  CivicGlyph.camera,
                  size: 25,
                  color: colors.accentOn,
                  strokeWidth: 2,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
