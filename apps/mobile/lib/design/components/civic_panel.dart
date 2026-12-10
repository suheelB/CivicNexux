import 'dart:math' as math;

import 'package:civic_nexus/design/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show Theme;

/// A flat panel: tonal surface, 1px hairline border and a soft inner highlight
/// along the top edge. The default container for all content in the app.
class CivicPanel extends StatelessWidget {
  const CivicPanel({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(CivicSpace.l),
    this.lifted = false,
    this.radius = CivicRadius.md,
    this.borderColor,
    this.background,
  });

  final Widget child;
  final EdgeInsetsGeometry padding;

  /// Sits one tonal step above the page (cards over the background).
  final bool lifted;
  final double radius;
  final Color? borderColor;
  final Color? background;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final Color fill = background ??
        (lifted ? colors.surfaceRaised : colors.surface);
    final BorderRadius borderRadius = BorderRadius.circular(radius);

    return DecoratedBox(
      decoration: BoxDecoration(
        color: fill,
        borderRadius: borderRadius,
        border: Border.all(
          color: borderColor ?? colors.border,
          width: CivicElevation.hairline,
        ),
      ),
      child: ClipRRect(
        borderRadius: borderRadius,
        child: Stack(
          children: <Widget>[
            // Inner highlight: 1px of light at the top edge, no shadow.
            Positioned.fill(
              child: IgnorePointer(
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.topCenter,
                      end: Alignment.bottomCenter,
                      colors: <Color>[
                        colors.textPrimary.withValues(alpha: 0.045),
                        const Color(0x00000000),
                      ],
                      stops: const <double>[0, 0.08],
                    ),
                  ),
                ),
              ),
            ),
            Padding(padding: padding, child: child),
          ],
        ),
      ),
    );
  }
}

/// Convenience access to the active palette without importing the theme.
abstract final class CivicThemeColors {
  /// Palette for the current theme.
  static CivicColors of(BuildContext context) {
    return Theme.of(context).brightness == Brightness.dark
        ? CivicColors.dark
        : CivicColors.light;
  }

  /// Palette for an explicit brightness (used by tests and the gallery).
  static CivicColors ofBrightness(Brightness brightness) =>
      brightness == Brightness.dark ? CivicColors.dark : CivicColors.light;
}

/// Ward identity badge: mono, hairline, always the same height.
class WardBadge extends StatelessWidget {
  const WardBadge({super.key, required this.label, this.highlighted = false});

  final String label;
  final bool highlighted;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Container(
      padding: const EdgeInsets.symmetric(
        horizontal: CivicSpace.s,
        vertical: CivicSpace.xxs + 1,
      ),
      decoration: BoxDecoration(
        color: highlighted
            ? colors.accent.withValues(alpha: 0.14)
            : colors.surface,
        borderRadius: CivicRadius.smAll,
        border: Border.all(
          color: highlighted ? colors.accent : colors.border,
          width: CivicElevation.hairline,
        ),
      ),
      child: Text(
        label.toUpperCase(),
        style: TextStyle(
          fontFamily: 'CivicMono',
          fontSize: 11,
          height: 1.4,
          letterSpacing: 0.8,
          fontWeight: FontWeight.w500,
          color: highlighted ? colors.accentText : colors.textSecondary,
          fontFeatures: const <FontFeature>[FontFeature.tabularFigures()],
        ),
      ),
    );
  }
}

/// Live GPS readout in tabular mono: `N 14.46440° E 75.92180°`.
///
/// Real information, not decoration: it is the fix the complaint will carry.
class CoordinateReadout extends StatelessWidget {
  const CoordinateReadout({
    super.key,
    required this.latitude,
    required this.longitude,
    this.accuracyM,
  });

  final double latitude;
  final double longitude;
  final double? accuracyM;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final String lat = latitude.abs().toStringAsFixed(5);
    final String lon = longitude.abs().toStringAsFixed(5);
    final String text = 'N $lat° · E $lon°'
        '${accuracyM == null ? '' : ' · ±${accuracyM!.round()} m'}';

    return Semantics(
      label: text,
      excludeSemantics: true,
      child: Text(
        text,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: TextStyle(
          fontFamily: 'CivicMono',
          fontSize: 12,
          height: 1.4,
          letterSpacing: 0.3,
          color: colors.textSecondary,
          fontFeatures: const <FontFeature>[FontFeature.tabularFigures()],
        ),
      ),
    );
  }
}

/// Ring that fills as GPS accuracy improves. Ambient animation is allowed here
/// because it is live status.
class AccuracyRing extends StatelessWidget {
  const AccuracyRing({
    super.key,
    required this.accuracyM,
    this.targetM = 15,
    this.size = 34,
  });

  final double accuracyM;
  final double targetM;
  final double size;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final double clamped = (accuracyM / (targetM * 2)).clamp(0.0, 1.0);
    final bool good = accuracyM <= targetM;
    return Semantics(
      label: 'GPS ±${accuracyM.round()} m',
      child: SizedBox.square(
        dimension: size,
        child: CustomPaint(
          painter: _AccuracyPainter(
            progress: 1 - clamped,
            color: good ? colors.accent : colors.warning,
            track: colors.border,
            stroke: 2,
          ),
          child: Center(
            child: Text(
              '±${accuracyM.round()}',
              style: TextStyle(
                fontFamily: 'CivicMono',
                fontSize: 9,
                height: 1.2,
                fontWeight: FontWeight.w500,
                color: good ? colors.accentText : colors.warning,
                fontFeatures: const <FontFeature>[FontFeature.tabularFigures()],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Corner ticks for the camera viewfinder. Each tick points inward and frames
/// the actual capture area, so it is information, not ornament.
class ViewfinderFrame extends StatelessWidget {
  const ViewfinderFrame({
    super.key,
    this.color,
    this.inset = 20,
    this.arm = 22,
    this.radius = CivicRadius.lg,
  });

  final Color? color;
  final double inset;
  final double arm;
  final double radius;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return IgnorePointer(
      child: CustomPaint(
        painter: _ViewfinderPainter(
          color: color ?? colors.textPrimary.withValues(alpha: 0.85),
          inset: inset,
          arm: arm,
          radius: radius,
        ),
      ),
    );
  }
}

/// A small glowing dot for live status (GPS fixed, syncing, offline). This is
/// one of the two places glow is allowed.
class LiveDot extends StatelessWidget {
  const LiveDot({
    super.key,
    this.color,
    this.size = 8,
    this.active = true,
  });

  final Color? color;
  final double size;
  final bool active;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final Color dot = color ?? (active ? colors.accent : colors.danger);
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: dot,
        shape: BoxShape.circle,
        boxShadow: active
            ? <BoxShadow>[
                BoxShadow(color: dot.withValues(alpha: 0.55), blurRadius: 8),
              ]
            : null,
      ),
    );
  }
}

class _AccuracyPainter extends CustomPainter {
  _AccuracyPainter({
    required this.progress,
    required this.color,
    required this.track,
    required this.stroke,
  });

  final double progress;
  final Color color;
  final Color track;
  final double stroke;

  @override
  void paint(Canvas canvas, Size size) {
    final Rect rect = Offset.zero & size;
    final Paint base = Paint()
      ..color = track
      ..style = PaintingStyle.stroke
      ..strokeWidth = stroke;
    final Paint arc = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = stroke
      ..strokeCap = StrokeCap.round;
    final Rect ring = rect.deflate(stroke / 2 + 1);
    canvas.drawArc(ring, 0, math.pi * 2, false, base);
    canvas.drawArc(ring, -math.pi / 2, math.pi * 2 * progress, false, arc);
  }

  @override
  bool shouldRepaint(_AccuracyPainter oldDelegate) =>
      oldDelegate.progress != progress ||
      oldDelegate.color != color ||
      oldDelegate.track != track;
}

class _ViewfinderPainter extends CustomPainter {
  _ViewfinderPainter({
    required this.color,
    required this.inset,
    required this.arm,
    required this.radius,
  });

  final Color color;
  final double inset;
  final double arm;
  final double radius;

  @override
  void paint(Canvas canvas, Size size) {
    final Paint paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = CivicElevation.hairline + 0.5
      ..strokeCap = StrokeCap.round;
    final double l = inset;
    final double t = inset;
    final double r = size.width - inset;
    final double b = size.height - inset;
    final double rr = radius;

    // Top-left
    canvas.drawPath(
      Path()
        ..moveTo(l, t + arm)
        ..lineTo(l, t + rr)
        ..quadraticBezierTo(l, t, l + rr, t)
        ..lineTo(l + arm, t),
      paint,
    );
    // Top-right
    canvas.drawPath(
      Path()
        ..moveTo(r - arm, t)
        ..lineTo(r - rr, t)
        ..quadraticBezierTo(r, t, r, t + rr)
        ..lineTo(r, t + arm),
      paint,
    );
    // Bottom-right
    canvas.drawPath(
      Path()
        ..moveTo(r, b - arm)
        ..lineTo(r, b - rr)
        ..quadraticBezierTo(r, b, r - rr, b)
        ..lineTo(r - arm, b),
      paint,
    );
    // Bottom-left
    canvas.drawPath(
      Path()
        ..moveTo(l + arm, b)
        ..lineTo(l + rr, b)
        ..quadraticBezierTo(l, b, l, b - rr)
        ..lineTo(l, b - arm),
      paint,
    );
  }

  @override
  bool shouldRepaint(_ViewfinderPainter oldDelegate) =>
      oldDelegate.color != color ||
      oldDelegate.inset != inset ||
      oldDelegate.arm != arm ||
      oldDelegate.radius != radius;
}
