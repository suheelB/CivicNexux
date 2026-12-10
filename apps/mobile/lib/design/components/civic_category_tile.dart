import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/motion.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:flutter/widgets.dart';

/// A category choice: custom glyph, the active-language label and the other
/// language at the same size, so a Kannada-first citizen and an English reader
/// see the same thing.
///
/// Selected state is an accent hairline plus a check corner, never a colour
/// wash.
class CivicCategoryTile extends StatelessWidget {
  const CivicCategoryTile({
    super.key,
    required this.glyph,
    required this.label,
    this.secondaryLabel,
    required this.selected,
    required this.onTap,
    this.semanticLabel,
  });

  final CivicGlyph glyph;

  /// Label in the active language.
  final String label;

  /// The same category in the other language, when it helps to show both.
  final String? secondaryLabel;
  final bool selected;
  final VoidCallback onTap;
  final String? semanticLabel;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final bool animate = CivicMotionScope.of(context).animate;

    return Semantics(
      button: true,
      selected: selected,
      label: semanticLabel ??
          (secondaryLabel == null ? label : '$label, $secondaryLabel'),
      excludeSemantics: true,
      child: GestureDetector(
        onTap: onTap,
        child: AnimatedContainer(
          duration: animate ? CivicDuration.base : Duration.zero,
          curve: CivicCurves.standard,
          // A floor, not a fixed height: the tile grows with font scaling.
          constraints: const BoxConstraints(minHeight: 132),
          padding: const EdgeInsets.all(CivicSpace.l),
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: selected
                  ? <Color>[
                      colors.accent.withValues(alpha: 0.32),
                      colors.surfaceRaised,
                    ]
                  : <Color>[
                      colors.surfaceRaised.withValues(alpha: 0.9),
                      colors.surface.withValues(alpha: 0.7),
                    ],
            ),
            borderRadius: CivicRadius.lgAll,
            border: Border.all(
              color: selected ? colors.accentText : colors.border,
              width: selected ? 1.4 : CivicElevation.hairline,
            ),
          ),
          child: Stack(
            children: <Widget>[
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Container(
                    width: 44,
                    height: 44,
                    decoration: BoxDecoration(
                      color: selected
                          ? colors.accent
                          : colors.textPrimary.withValues(alpha: 0.06),
                      borderRadius: BorderRadius.circular(CivicRadius.md),
                    ),
                    child: Center(
                      child: CivicIcon(
                        glyph,
                        size: 25,
                        color: selected
                            ? colors.accentOn
                            : colors.textPrimary,
                      ),
                    ),
                  ),
                  const SizedBox(height: CivicSpace.l),
                  Text(
                    label,
                    maxLines: 2,
                    style: TextStyle(
                      fontFamily: 'CivicSans',
                      fontFamilyFallback: const <String>['CivicSansKn'],
                      fontSize: 15,
                      height: 1.4,
                      fontWeight: FontWeight.w600,
                      color: colors.textPrimary,
                    ),
                  ),
                  const SizedBox(height: 2),
                  if (secondaryLabel != null)
                    Text(
                      secondaryLabel!,
                      maxLines: 2,
                      style: TextStyle(
                        fontFamily: 'CivicSans',
                        fontFamilyFallback: const <String>['CivicSansKn'],
                        fontSize: 15,
                        height: 1.4,
                        fontWeight: FontWeight.w400,
                        color: colors.textSecondary,
                      ),
                    ),
                ],
              ),
              if (selected)
                Positioned(
                  top: 0,
                  right: 0,
                  child: Container(
                    width: 22,
                    height: 22,
                    decoration: BoxDecoration(
                      color: colors.accent,
                      borderRadius: const BorderRadius.only(
                        topRight: Radius.circular(CivicRadius.sm),
                        bottomLeft: Radius.circular(CivicRadius.sm),
                      ),
                    ),
                    child: Center(
                      child: CivicIcon(
                        CivicGlyph.check,
                        size: 13,
                        color: colors.accentOn,
                        strokeWidth: 2.2,
                      ),
                    ),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
