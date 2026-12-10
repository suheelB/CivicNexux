import 'dart:async' show unawaited;
import 'dart:math' as math;
import 'dart:ui' show lerpDouble;

import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/motion.dart';
import 'package:civic_nexus/design/theme.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:flutter/physics.dart';
import 'package:material_ui/material_ui.dart';

/// Visual weight of a button. Exactly one primary action per screen.
enum CivicButtonVariant { primary, secondary, tertiary, destructive }

/// Height class. Both respect the 52dp minimum touch height.
enum CivicButtonSize { large, regular }

/// The app's action control.
///
/// * Primary: accent fill, a single edge-light sweep on first appearance, a 3%
///   compress with a spring release, a light haptic and a label that morphs
///   into a progress ring while [loading].
/// * Secondary: hairline outline on a raised surface.
/// * Tertiary: text-only, no container.
/// * Destructive: danger outline and danger label, never a solid red block.
///
/// A disabled button explains itself: [disabledReason] is exposed to screen
/// readers and shown as a tooltip, so a dead control is never mysterious.
class CivicButton extends StatefulWidget {
  const CivicButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.variant = CivicButtonVariant.primary,
    this.icon,
    this.loading = false,
    this.disabledReason,
    this.size = CivicButtonSize.large,
    this.expand = true,
  });

  /// Already-localised label.
  final String label;

  /// Null disables the button; [disabledReason] should then be set.
  final VoidCallback? onPressed;
  final CivicButtonVariant variant;
  final CivicGlyph? icon;

  /// Replaces the label with an indeterminate progress ring.
  final bool loading;

  /// Why the action cannot run right now, in the active language.
  final String? disabledReason;
  final CivicButtonSize size;

  /// Fill the parent width (the default for hero actions).
  final bool expand;

  @override
  State<CivicButton> createState() => _CivicButtonState();
}

class _CivicButtonState extends State<CivicButton>
    with TickerProviderStateMixin {
  late final AnimationController _press = AnimationController(
    vsync: this,
    lowerBound: 0,
    upperBound: 1,
  );

  /// Runs exactly once per appearance: the accent edge catches the light.
  late final AnimationController _sweep = AnimationController(
    vsync: this,
    duration: CivicDuration.intro,
  );

  bool _sweeping = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final bool animate = CivicMotionScope.of(context).animate;
    if (!_sweeping && animate && widget.variant == CivicButtonVariant.primary) {
      _sweeping = true;
      _sweep.forward(from: 0);
    }
  }

  @override
  void dispose() {
    _press.dispose();
    _sweep.dispose();
    super.dispose();
  }

  bool get _enabled => widget.onPressed != null && !widget.loading;

  void _down(TapDownDetails _) {
    if (!_enabled) {
      return;
    }
    final bool animate = CivicMotionScope.of(context).animate;
    if (!animate) {
      return;
    }
    _press.animateTo(
      1,
      duration: CivicDuration.fast,
      curve: CivicCurves.standard,
    );
  }

  void _release() {
    if (!_press.isAnimating && _press.value == 0) {
      return;
    }
    _press.animateWith(
      SpringSimulation(CivicSprings.press, _press.value, 0, 0.2),
    );
  }

  void _activate() {
    if (!_enabled) {
      return;
    }
    // Haptics are fire-and-forget: the action must never wait on a platform
    // channel reply.
    unawaited(hapticTick());
    widget.onPressed!();
  }

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final bool animate = CivicMotionScope.of(context).animate;
    final bool lite = CivicEffectsScope.of(context).lite;

    final double height = widget.size == CivicButtonSize.large ? 56 : 52;
    final _ButtonPaint paint = _ButtonPaint.forVariant(
      widget.variant,
      colors,
      enabled: _enabled,
    );

    final Widget content = AnimatedSwitcher(
      duration: CivicMotionScope.of(context).duration(CivicDuration.base),
      switchInCurve: CivicCurves.standard,
      switchOutCurve: CivicCurves.exit,
      child: widget.loading
          ? _LoadingRing(
              key: const ValueKey<String>('loading'),
              color: paint.foreground,
            )
          : Row(
              key: const ValueKey<String>('label'),
              mainAxisSize: MainAxisSize.min,
              mainAxisAlignment: MainAxisAlignment.center,
              children: <Widget>[
                if (widget.icon != null) ...<Widget>[
                  CivicIcon(
                    widget.icon!,
                    size: 22,
                    color: paint.foreground,
                    strokeWidth: 1.9,
                  ),
                  const SizedBox(width: CivicSpace.s),
                ],
                Flexible(
                  child: Text(
                    widget.label,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontFamily: 'CivicSans',
                      fontFamilyFallback: const <String>['CivicSansKn'],
                      fontSize: widget.size == CivicButtonSize.large ? 18 : 16,
                      fontWeight: FontWeight.w600,
                      height: 1.3,
                      letterSpacing: 0.1,
                      color: paint.foreground,
                    ),
                  ),
                ),
              ],
            ),
    );

    final Widget button = Semantics(
      button: true,
      enabled: _enabled,
      label: widget.label,
      hint: _enabled ? null : widget.disabledReason,
      child: Tooltip(
        message: _enabled ? '' : (widget.disabledReason ?? ''),
        child: GestureDetector(
          behavior: HitTestBehavior.opaque,
          onTapDown: _down,
          onTapUp: (TapUpDetails _) {
            _release();
            _activate();
          },
          onTapCancel: _release,
          child: AnimatedBuilder(
            animation: _press,
            builder: (BuildContext context, Widget? child) {
              final double scale = 1 - 0.028 * _press.value;
              return Transform.scale(scale: scale, child: child);
            },
            child: MouseRegion(
              cursor: _enabled
                  ? SystemMouseCursors.click
                  : SystemMouseCursors.basic,
              child: ConstrainedBox(
                constraints: BoxConstraints(minHeight: height),
                child: Container(
                  width: widget.expand ? double.infinity : null,
                  padding: EdgeInsets.symmetric(
                    horizontal: widget.variant == CivicButtonVariant.tertiary
                        ? CivicSpace.m
                        : CivicSpace.xl,
                    vertical: CivicSpace.m,
                  ),
                  decoration: paint.decoration,
                  child: Center(widthFactor: 1, child: content),
                ),
              ),
            ),
          ),
        ),
      ),
    );

    // Glow exists only on the primary action, and only when it is enabled.
    final Widget glowing = widget.variant == CivicButtonVariant.primary &&
            _enabled &&
            !lite
        ? DecoratedBox(
            decoration: BoxDecoration(
              borderRadius: CivicRadius.full,
              boxShadow: <BoxShadow>[
                BoxShadow(
                  color: colors.glow,
                  blurRadius: 22,
                  spreadRadius: 0.5,
                ),
              ],
            ),
            child: button,
          )
        : button;

    if (widget.variant != CivicButtonVariant.primary || !animate) {
      return glowing;
    }
    return AnimatedBuilder(
      animation: _sweep,
      builder: (BuildContext context, Widget? child) {
        return Stack(
          children: <Widget>[
            child!,
            // The sweep is a thin light band clipped to the button shape; it
            // runs once and then never again.
            Positioned.fill(
              child: IgnorePointer(
                child: ClipRRect(
                  borderRadius: CivicRadius.full,
                  child: CustomPaint(
                    painter: _SweepPainter(
                      progress: _sweep.value,
                      color: colors.accentOn.withValues(alpha: 0.20),
                    ),
                  ),
                ),
              ),
            ),
          ],
        );
      },
      child: glowing,
    );
  }
}

/// Colours and decoration for one button variant.
class _ButtonPaint {
  const _ButtonPaint({
    required this.foreground,
    required this.decoration,
  });

  final Color foreground;
  final BoxDecoration decoration;

  factory _ButtonPaint.forVariant(
    CivicButtonVariant variant,
    CivicColors colors, {
    required bool enabled,
  }) {
    final double opacity = enabled ? 1 : 0.38;
    switch (variant) {
      case CivicButtonVariant.primary:
        // A disabled primary is not a dim lime button: it steps back to a
        // neutral surface so it reads as unavailable, not broken.
        if (!enabled) {
          return _ButtonPaint(
            foreground: colors.textSecondary,
            decoration: BoxDecoration(
              color: colors.surface,
              borderRadius: CivicRadius.full,
              border: Border.all(
                color: colors.border,
                width: CivicElevation.hairline,
              ),
            ),
          );
        }
        return _ButtonPaint(
          foreground: colors.accentOn,
          decoration: BoxDecoration(
            color: colors.accent,
            borderRadius: CivicRadius.full,
            border: Border.all(
              color: colors.accentOn.withValues(alpha: 0.10),
              width: CivicElevation.hairline,
            ),
          ),
        );
      case CivicButtonVariant.secondary:
        return _ButtonPaint(
          foreground: colors.textPrimary.withValues(alpha: opacity),
          decoration: BoxDecoration(
            color: colors.surfaceRaised.withValues(alpha: opacity),
            borderRadius: CivicRadius.full,
            border: Border.all(
              color: colors.border.withValues(alpha: opacity),
              width: CivicElevation.hairline,
            ),
          ),
        );
      case CivicButtonVariant.tertiary:
        return _ButtonPaint(
          foreground: colors.accentText.withValues(alpha: opacity),
          decoration: BoxDecoration(
            color: const Color(0x00000000),
            borderRadius: CivicRadius.full,
          ),
        );
      case CivicButtonVariant.destructive:
        return _ButtonPaint(
          foreground: colors.danger.withValues(alpha: opacity),
          decoration: BoxDecoration(
            color: colors.danger.withValues(alpha: enabled ? 0.06 : 0),
            borderRadius: CivicRadius.full,
            border: Border.all(
              color: colors.danger.withValues(alpha: opacity * 0.65),
              width: CivicElevation.hairline,
            ),
          ),
        );
    }
  }
}

/// A determinate-looking ring drawn by us rather than Material's spinner, so it
/// matches the icon stroke weight and never inherits an unexpected colour.
class _LoadingRing extends StatefulWidget {
  const _LoadingRing({super.key, required this.color});

  final Color color;

  @override
  State<_LoadingRing> createState() => _LoadingRingState();
}

class _LoadingRingState extends State<_LoadingRing>
    with SingleTickerProviderStateMixin {
  late final AnimationController _spin = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 900),
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (CivicMotionScope.of(context).animate) {
      if (!_spin.isAnimating) {
        _spin.repeat();
      }
    } else {
      _spin.stop();
      _spin.value = 0;
    }
  }

  @override
  void dispose() {
    _spin.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return SizedBox.square(
      dimension: 20,
      child: RotationTransition(
        turns: _spin,
        child: CustomPaint(
          painter: _RingPainter(color: widget.color),
          size: const Size.square(20),
        ),
      ),
    );
  }
}

class _RingPainter extends CustomPainter {
  _RingPainter({required this.color});

  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final Rect rect = (Offset.zero & size).deflate(1.6);
    canvas.drawArc(
      rect,
      -math.pi / 2,
      math.pi * 1.45,
      false,
      Paint()
        ..color = color
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2.2
        ..strokeCap = StrokeCap.round,
    );
  }

  @override
  bool shouldRepaint(_RingPainter oldDelegate) => oldDelegate.color != color;
}

class _SweepPainter extends CustomPainter {
  _SweepPainter({required this.progress, required this.color});

  final double progress;
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    if (progress <= 0 || progress >= 1) {
      return;
    }
    // A 40% wide band travelling left to right, eased so it fades in and out.
    final double x = lerpDouble(-0.4, 1.4, progress)!;
    final Rect band = Rect.fromLTWH(
      size.width * x,
      0,
      size.width * 0.4,
      size.height,
    );
    final Paint paint = Paint()
      ..shader = LinearGradient(
        colors: <Color>[
          color.withValues(alpha: 0),
          color,
          color.withValues(alpha: 0),
        ],
      ).createShader(band);
    canvas.drawRect(band, paint);
  }

  @override
  bool shouldRepaint(_SweepPainter oldDelegate) =>
      oldDelegate.progress != progress || oldDelegate.color != color;
}
