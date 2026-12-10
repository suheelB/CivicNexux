import 'dart:math' as math;

import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/motion.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:flutter/widgets.dart';

/// The signature background: a deep sky with three soft light fields, an orbit
/// ring and a handful of signal dots.
///
/// This is the only decoration the system allows. It sits behind content, never
/// on top of it; with "lite effects" on, the extra fields and orbit are dropped
/// so a low-memory phone paints one cheap gradient.
class AuroraBackground extends StatelessWidget {
  const AuroraBackground({
    super.key,
    required this.child,
    this.intensity = 1,
    this.orbit = true,
  });

  final Widget child;

  /// 0 hides the aurora completely, 1 is the standard night sky.
  final double intensity;

  /// Draw the orbit ring and signal dots.
  final bool orbit;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final bool lite = CivicEffectsScope.of(context).lite;
    return ColoredBox(
      color: colors.bg,
      child: Stack(
        children: <Widget>[
          Positioned.fill(
            child: IgnorePointer(
              child: CustomPaint(
                painter: _AuroraPainter(
                  colors: colors,
                  intensity: lite ? math.min(intensity, 0.55) : intensity,
                  lite: lite,
                  orbit: orbit,
                ),
              ),
            ),
          ),
          child,
        ],
      ),
    );
  }
}

/// Big opening statement: one calm lead line, then an accent line. The accent
/// line is the second half of the thought, not a highlighted word.
class CivicHeadline extends StatelessWidget {
  const CivicHeadline({
    super.key,
    required this.text,
    this.accent,
    this.maxLines,
    this.align = TextAlign.start,
  });

  final String text;

  /// Printed on its own line in the accent light colour.
  final String? accent;
  final int? maxLines;
  final TextAlign align;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final bool kannada = Localizations.localeOf(context).languageCode == 'kn';
    final TextStyle base = TextStyle(
      fontFamily: 'CivicSans',
      fontFamilyFallback: const <String>['CivicSansKn'],
      fontSize: kannada ? 31 : 33,
      height: kannada ? 1.3 : 1.14,
      fontWeight: FontWeight.w700,
      letterSpacing: kannada ? 0 : -0.7,
      color: colors.textPrimary,
    );
    // Display type is capped at 140%: at 200% a 66px headline breaks words in
    // half. Body text still follows the full system scale.
    return MediaQuery.withClampedTextScaling(
      maxScaleFactor: 1.4,
      child: Text.rich(
        TextSpan(
          children: <InlineSpan>[
            TextSpan(text: text),
            if (accent != null) ...<InlineSpan>[
              const TextSpan(text: '\n'),
              TextSpan(
                text: accent,
                style: base.copyWith(color: colors.accentText),
              ),
            ],
          ],
        ),
        textAlign: align,
        maxLines: maxLines,
        overflow: maxLines == null ? null : TextOverflow.ellipsis,
        style: base,
      ),
    );
  }
}

/// Three small steps for a short flow: filled pills for done/current, dots for
/// the rest. Progress is information, so it is written, not only coloured.
class CivicStepDots extends StatelessWidget {
  const CivicStepDots({
    super.key,
    required this.count,
    required this.active,
    this.semanticLabel,
  });

  final int count;
  final int active;
  final String? semanticLabel;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Semantics(
      label: semanticLabel,
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          for (int i = 0; i < count; i++) ...<Widget>[
            AnimatedContainer(
              duration: CivicDuration.base,
              curve: CivicCurves.emphasised,
              width: i <= active ? 20 : 7,
              height: 7,
              decoration: BoxDecoration(
                color: i <= active ? colors.accentText : colors.border,
                borderRadius: BorderRadius.circular(4),
              ),
            ),
            if (i < count - 1) const SizedBox(width: 6),
          ],
        ],
      ),
    );
  }
}

/// The Civic Nexus mark: a signal beacon on the city tile. Drawn, not an asset,
/// so it inherits the active palette.
class CivicBrandMark extends StatelessWidget {
  const CivicBrandMark({super.key, this.size = 44, this.glow = false});

  final double size;
  final bool glow;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return SizedBox.square(
      dimension: size,
      child: CustomPaint(
        painter: _MarkPainter(colors: colors, glow: glow),
      ),
    );
  }
}

/// Floating pill used on top of the aurora for small live facts.
class CivicSignalPill extends StatelessWidget {
  const CivicSignalPill({
    super.key,
    required this.label,
    this.color,
    this.live = true,
  });

  final String label;
  final Color? color;
  final bool live;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    final Color tone = color ?? colors.accentText;
    return Container(
      padding: const EdgeInsets.symmetric(
        horizontal: CivicSpace.m,
        vertical: CivicSpace.xs + 2,
      ),
      decoration: BoxDecoration(
        color: colors.surface.withValues(alpha: 0.72),
        borderRadius: CivicRadius.full,
        border: Border.all(color: colors.border),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          if (live) ...<Widget>[
            Container(
              width: 7,
              height: 7,
              decoration: BoxDecoration(
                color: tone,
                shape: BoxShape.circle,
                boxShadow: <BoxShadow>[
                  BoxShadow(color: tone.withValues(alpha: 0.6), blurRadius: 8),
                ],
              ),
            ),
            const SizedBox(width: CivicSpace.s - 2),
          ],
          Flexible(
            child: Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                fontFamily: 'CivicSans',
                fontFamilyFallback: const <String>['CivicSansKn'],
                fontSize: 12,
                height: 1.4,
                fontWeight: FontWeight.w600,
                color: colors.textSecondary,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Round, quiet back control used instead of a stock app bar on short flows.
class CivicBackButton extends StatelessWidget {
  const CivicBackButton({
    super.key,
    required this.onPressed,
    this.semanticLabel = 'Back',
  });

  final VoidCallback onPressed;
  final String semanticLabel;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Semantics(
      button: true,
      label: semanticLabel,
      child: GestureDetector(
        onTap: onPressed,
        child: Container(
          width: CivicSpace.touchTarget,
          height: CivicSpace.touchTarget,
          decoration: BoxDecoration(
            color: colors.surface.withValues(alpha: 0.72),
            shape: BoxShape.circle,
            border: Border.all(color: colors.border),
          ),
          child: Center(
            child: Transform.rotate(
              angle: math.pi,
              child: CivicIcon(
                CivicGlyph.chevron,
                size: 20,
                color: colors.textPrimary,
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _AuroraPainter extends CustomPainter {
  _AuroraPainter({
    required this.colors,
    required this.intensity,
    required this.lite,
    required this.orbit,
  });

  final CivicColors colors;
  final double intensity;
  final bool lite;
  final bool orbit;

  void _field(Canvas canvas, Size size, Offset centre, double radius, Color c) {
    final Paint paint = Paint()
      ..shader = RadialGradient(
        colors: <Color>[c, c.withValues(alpha: 0)],
        stops: const <double>[0, 1],
      ).createShader(Rect.fromCircle(center: centre, radius: radius));
    canvas.drawCircle(centre, radius, paint);
  }

  @override
  void paint(Canvas canvas, Size size) {
    if (intensity <= 0) {
      return;
    }
    final double w = size.width;
    final double h = size.height;
    final double k = intensity;

    // Violet above the title, coral low on the right, mint on the far left.
    _field(
      canvas,
      size,
      Offset(w * 0.92, h * 0.04),
      h * 0.42,
      colors.accentText.withValues(alpha: 0.16 * k),
    );
    if (!lite) {
      _field(
        canvas,
        size,
        Offset(w * 0.02, h * 0.52),
        h * 0.30,
        colors.severityCritical.withValues(alpha: 0.10 * k),
      );
      _field(
        canvas,
        size,
        Offset(w * 0.86, h * 0.68),
        h * 0.26,
        colors.success.withValues(alpha: 0.08 * k),
      );
    }

    if (!orbit) {
      return;
    }
    // Orbit: three thin rings leaving the top-right corner, with signal dots.
    final Offset centre = Offset(w * 1.02, -h * 0.02);
    final Paint ring = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1
      ..color = colors.textPrimary.withValues(alpha: 0.07 * k);
    for (final double r in <double>[h * 0.26, h * 0.36, h * 0.5]) {
      canvas.drawCircle(centre, r, ring);
    }
    final Paint dot = Paint()..color = colors.accentText.withValues(alpha: 0.5 * k);
    for (final double a in <double>[-0.9, 0.4, 1.9]) {
      final double r = h * 0.36;
      canvas.drawCircle(
        centre + Offset(r * math.cos(a), r * math.sin(a)),
        1.8,
        dot,
      );
    }
  }

  @override
  bool shouldRepaint(_AuroraPainter oldDelegate) =>
      oldDelegate.colors != colors ||
      oldDelegate.intensity != intensity ||
      oldDelegate.lite != lite ||
      oldDelegate.orbit != orbit;
}

class _MarkPainter extends CustomPainter {
  _MarkPainter({required this.colors, required this.glow});

  final CivicColors colors;
  final bool glow;

  @override
  void paint(Canvas canvas, Size size) {
    final Rect rect = Offset.zero & size;
    final BorderRadius radius = BorderRadius.circular(size.width * 0.34);
    final RRect body = radius.toRRect(rect);

    if (glow) {
      canvas.drawRRect(
        body.inflate(1),
        Paint()
          ..color = colors.glow
          ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 12),
      );
    }
    canvas.drawRRect(
      body,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: <Color>[colors.accentText, colors.accent],
        ).createShader(rect),
    );

    // The mark is a civic signal: a solid citizen core with three waves
    // reaching out to the ward. It reads at 24px and at 84px.
    final Paint ink = Paint()..color = colors.accentOn;
    final Offset core = Offset(size.width * 0.40, size.height * 0.62);
    canvas.drawCircle(core, size.width * 0.095, ink);
    final Paint wave = Paint()
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;
    for (int i = 0; i < 3; i++) {
      final double radius = size.width * (0.17 + i * 0.095);
      wave
        ..strokeWidth = size.width * 0.052
        ..color = colors.accentOn.withValues(alpha: 0.95 - i * 0.24);
      canvas.drawArc(
        Rect.fromCircle(center: core, radius: radius),
        -math.pi * 0.42,
        math.pi * 0.62,
        false,
        wave,
      );
    }
  }

  @override
  bool shouldRepaint(_MarkPainter oldDelegate) =>
      oldDelegate.colors != colors || oldDelegate.glow != glow;
}
