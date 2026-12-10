import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/motion.dart';
import 'package:civic_nexus/design/theme.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:flutter/physics.dart';
import 'package:flutter/widgets.dart';

/// Segmented language switch: both labels stay visible, the active one is bold,
/// and a hairline thumb slides between them on a spring.
///
/// Tapping either label selects it. The control is one accessibility node with
/// a spoken label, and both halves are at least 48dp tall.
class CivicLanguageToggle extends StatefulWidget {
  const CivicLanguageToggle({
    super.key,
    required this.kannadaSelected,
    required this.onChanged,
    this.kannadaLabel = 'ಕನ್ನಡ',
    this.englishLabel = 'EN',
    this.semanticLabel,
  });

  final bool kannadaSelected;

  /// Called with true when Kannada is chosen, false for English.
  final ValueChanged<bool> onChanged;
  final String kannadaLabel;
  final String englishLabel;
  final String? semanticLabel;

  @override
  State<CivicLanguageToggle> createState() => _CivicLanguageToggleState();
}

class _CivicLanguageToggleState extends State<CivicLanguageToggle>
    with SingleTickerProviderStateMixin {
  static const double _height = 48;
  static const double _width = 156;
  late final AnimationController _thumb = AnimationController(
    vsync: this,
    value: widget.kannadaSelected ? 0 : 1,
  );

  @override
  void didUpdateWidget(CivicLanguageToggle oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.kannadaSelected != widget.kannadaSelected) {
      final bool animate = CivicMotionScope.of(context).animate;
      if (!animate) {
        _thumb.value = widget.kannadaSelected ? 0 : 1;
        return;
      }
      _thumb.animateWith(
        SpringSimulation(
          CivicSprings.thumb,
          _thumb.value,
          widget.kannadaSelected ? 0 : 1,
          0,
        ),
      );
    }
  }

  @override
  void dispose() {
    _thumb.dispose();
    super.dispose();
  }

  void _select(bool kannada) {
    if (kannada == widget.kannadaSelected) {
      return;
    }
    hapticTick();
    widget.onChanged(kannada);
  }

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);

    return Semantics(
      container: true,
      label: widget.semanticLabel,
      child: Container(
        width: _width,
        height: _height,
        padding: const EdgeInsets.all(CivicSpace.xxs + 2),
        decoration: BoxDecoration(
          color: colors.surface,
          borderRadius: CivicRadius.full,
          border: Border.all(
            color: colors.border,
            width: CivicElevation.hairline,
          ),
        ),
        child: LayoutBuilder(
          builder: (BuildContext context, BoxConstraints constraints) {
            final double segment = (constraints.maxWidth - 4) / 2;
            return Stack(
              children: <Widget>[
                AnimatedBuilder(
                  animation: _thumb,
                  builder: (BuildContext context, Widget? child) {
                    return Positioned(
                      left: 2 + segment * _thumb.value,
                      top: 0,
                      bottom: 0,
                      width: segment,
                      child: child!,
                    );
                  },
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      color: colors.accent.withValues(alpha: 0.16),
                      borderRadius: CivicRadius.full,
                      border: Border.all(
                        color: colors.accent.withValues(alpha: 0.85),
                        width: CivicElevation.hairline,
                      ),
                    ),
                  ),
                ),
                Row(
                  children: <Widget>[
                    _Label(
                      text: widget.kannadaLabel,
                      active: widget.kannadaSelected,
                      onTap: () => _select(true),
                      height: _height,
                    ),
                    _Label(
                      text: widget.englishLabel,
                      active: !widget.kannadaSelected,
                      onTap: () => _select(false),
                      height: _height,
                    ),
                  ],
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}

class _Label extends StatelessWidget {
  const _Label({
    required this.text,
    required this.active,
    required this.onTap,
    required this.height,
  });

  final String text;
  final bool active;
  final VoidCallback onTap;
  final double height;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Expanded(
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: onTap,
        child: SizedBox(
          height: height,
          child: Center(
            child: Text(
              text,
              maxLines: 1,
              style: TextStyle(
                fontFamily: 'CivicSans',
                fontFamilyFallback: const <String>['CivicSansKn'],
                fontSize: 14,
                height: 1.45,
                fontWeight: active ? FontWeight.w700 : FontWeight.w400,
                color: active ? colors.accentText : colors.textSecondary,
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Sun/moon theme control that morphs between the two glyphs.
///
/// A tap cycles system -> night -> day, and the tooltip says which is next.
class CivicThemeToggle extends StatelessWidget {
  const CivicThemeToggle({
    super.key,
    required this.isDark,
    required this.onPressed,
    required this.semanticLabel,
  });

  final bool isDark;
  final VoidCallback onPressed;
  final String semanticLabel;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final bool animate = CivicMotionScope.of(context).animate;
    return Semantics(
      button: true,
      label: semanticLabel,
      child: GestureDetector(
        onTap: () {
          hapticTick();
          onPressed();
        },
        child: Container(
          width: CivicSpace.touchTarget,
          height: CivicSpace.touchTarget,
          decoration: BoxDecoration(
            color: colors.surface,
            shape: BoxShape.circle,
            border: Border.all(
              color: colors.border,
              width: CivicElevation.hairline,
            ),
          ),
          child: Center(
            child: AnimatedSwitcher(
              duration: animate
                  ? CivicDuration.base
                  : Duration.zero,
              transitionBuilder: (Widget child, Animation<double> animation) {
                return RotationTransition(
                  turns: Tween<double>(
                    begin: -0.12,
                    end: 0,
                  ).animate(animation),
                  child: ScaleTransition(scale: animation, child: child),
                );
              },
              child: CivicIcon(
                isDark ? CivicGlyph.moon : CivicGlyph.sun,
                key: ValueKey<bool>(isDark),
                size: 22,
                color: colors.textPrimary,
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Settings switch: tactile thumb with a spring detent, a 1.5px glow when on,
/// and a 48dp touch target including the label row.
class CivicSwitch extends StatelessWidget {
  const CivicSwitch({
    super.key,
    required this.value,
    required this.onChanged,
    this.semanticLabel,
  });

  final bool value;
  final ValueChanged<bool> onChanged;
  final String? semanticLabel;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final bool animate = CivicMotionScope.of(context).animate;

    return Semantics(
      toggled: value,
      label: semanticLabel,
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: () {
          hapticTick();
          onChanged(!value);
        },
        child: SizedBox(
          height: CivicSpace.touchTarget,
          width: 64,
          child: Center(
            child: AnimatedContainer(
              duration: animate ? CivicDuration.base : Duration.zero,
              curve: CivicCurves.emphasised,
              width: 54,
              height: 30,
              padding: const EdgeInsets.all(3),
              decoration: BoxDecoration(
                color: value
                    ? colors.accent.withValues(alpha: 0.25)
                    : colors.surface,
                borderRadius: CivicRadius.full,
                border: Border.all(
                  color: value ? colors.accent : colors.border,
                  width: value ? 1.5 : CivicElevation.hairline,
                ),
                boxShadow: value
                    ? <BoxShadow>[
                        BoxShadow(
                          color: colors.accent.withValues(alpha: 0.30),
                          blurRadius: 6,
                        ),
                      ]
                    : null,
              ),
              child: AnimatedAlign(
                duration: animate ? CivicDuration.base : Duration.zero,
                curve: CivicCurves.emphasised,
                alignment: value ? Alignment.centerRight : Alignment.centerLeft,
                child: Container(
                  width: 22,
                  height: 22,
                  decoration: BoxDecoration(
                    color: value ? colors.accent : colors.textSecondary,
                    shape: BoxShape.circle,
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
