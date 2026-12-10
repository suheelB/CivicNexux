import 'dart:math' as math;

import 'package:civic_nexus/design/tokens.dart';
import 'package:flutter/widgets.dart';

/// The app's custom line-icon set: one family, one stroke weight, drawn here so
/// no stock Material or mixed icon pack appears in the interface.
enum CivicGlyph {
  pothole,
  garbage,
  drainage,
  road,
  camera,
  pin,
  map,
  list,
  bell,
  settings,
  sun,
  moon,
  check,
  chevron,
  clock,
  warning,
  share,
  lock,
  grid,
}

/// A glyph from the Civic Instrument icon set.
///
/// Strokes are [strokeWidth] (1.75 by default) in the current colour, drawn in a
/// 24x24 box scaled to [size]. Decorative by default; pass [semanticLabel] when
/// the icon is the only label for an action.
class CivicIcon extends StatelessWidget {
  const CivicIcon(
    this.glyph, {
    super.key,
    this.size = 24,
    this.color,
    this.strokeWidth = 1.75,
    this.semanticLabel,
  });

  final CivicGlyph glyph;
  final double size;
  final Color? color;
  final double strokeWidth;
  final String? semanticLabel;

  @override
  Widget build(BuildContext context) {
    final Widget painted = SizedBox.square(
      dimension: size,
      child: CustomPaint(
        painter: _GlyphPainter(
          glyph: glyph,
          color: color ?? DefaultTextStyle.of(context).style.color ??
              const Color(0xFF000000),
          strokeWidth: strokeWidth,
        ),
      ),
    );
    if (semanticLabel == null) {
      return ExcludeSemantics(child: painted);
    }
    return Semantics(label: semanticLabel, image: true, child: painted);
  }
}

/// Marker for a severity level: shape carries the meaning, colour reinforces it.
class SeverityMarker extends StatelessWidget {
  const SeverityMarker({
    super.key,
    required this.severity,
    required this.color,
    this.size = 12,
  });

  final Severity severity;
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) {
    return ExcludeSemantics(
      child: SizedBox.square(
        dimension: size,
        child: CustomPaint(
          painter: _MarkerPainter(CivicColors.shapeOf(severity), color),
        ),
      ),
    );
  }
}

class _GlyphPainter extends CustomPainter {
  _GlyphPainter({
    required this.glyph,
    required this.color,
    required this.strokeWidth,
  });

  final CivicGlyph glyph;
  final Color color;
  final double strokeWidth;

  @override
  void paint(Canvas canvas, Size size) {
    final double scale = size.width / 24;
    canvas.save();
    canvas.scale(scale);
    final Paint stroke = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = strokeWidth
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    final Paint fill = Paint()
      ..color = color
      ..style = PaintingStyle.fill;

    switch (glyph) {
      case CivicGlyph.pothole:
        canvas.drawOval(
          Rect.fromCenter(center: const Offset(12, 13.5), width: 15, height: 8),
          stroke,
        );
        canvas.drawOval(
          Rect.fromCenter(center: const Offset(12, 13.5), width: 9, height: 4),
          stroke,
        );
        canvas.drawLine(const Offset(3.5, 8), const Offset(6, 5.5), stroke);
        canvas.drawLine(const Offset(20.5, 8), const Offset(18, 5.5), stroke);
      case CivicGlyph.garbage:
        canvas.drawLine(const Offset(6, 7), const Offset(18, 7), stroke);
        canvas.drawLine(const Offset(9.5, 7), const Offset(9.5, 4.5), stroke);
        canvas.drawLine(const Offset(9.5, 4.5), const Offset(14.5, 4.5), stroke);
        canvas.drawLine(const Offset(14.5, 4.5), const Offset(14.5, 7), stroke);
        canvas.drawPath(
          Path()
            ..moveTo(7.5, 7)
            ..lineTo(8.6, 19.5)
            ..quadraticBezierTo(8.8, 20.5, 9.8, 20.5)
            ..lineTo(14.2, 20.5)
            ..quadraticBezierTo(15.2, 20.5, 15.4, 19.5)
            ..lineTo(16.5, 7),
          stroke,
        );
        canvas.drawLine(const Offset(10.8, 10), const Offset(11.2, 17.5), stroke);
        canvas.drawLine(const Offset(13.2, 10), const Offset(12.8, 17.5), stroke);
      case CivicGlyph.drainage:
        canvas.drawRRect(
          RRect.fromRectAndRadius(
            const Rect.fromLTWH(5, 5, 14, 9),
            const Radius.circular(2),
          ),
          stroke,
        );
        canvas.drawLine(const Offset(8.6, 6.5), const Offset(8.6, 12.5), stroke);
        canvas.drawLine(const Offset(12, 6.5), const Offset(12, 12.5), stroke);
        canvas.drawLine(const Offset(15.4, 6.5), const Offset(15.4, 12.5), stroke);
        canvas.drawPath(
          Path()
            ..moveTo(4, 17.5)
            ..quadraticBezierTo(6.5, 16, 9, 17.5)
            ..quadraticBezierTo(11.5, 19, 14, 17.5)
            ..quadraticBezierTo(16.5, 16, 20, 17.5),
          stroke,
        );
        canvas.drawPath(
          Path()
            ..moveTo(4, 20.5)
            ..quadraticBezierTo(6.5, 19, 9, 20.5)
            ..quadraticBezierTo(11.5, 22, 14, 20.5)
            ..quadraticBezierTo(16.5, 19, 20, 20.5),
          stroke,
        );
      case CivicGlyph.road:
        canvas.drawPath(
          Path()
            ..moveTo(7, 20.5)
            ..lineTo(10, 3.5)
            ..lineTo(14, 3.5)
            ..lineTo(17, 20.5),
          stroke,
        );
        canvas.drawLine(const Offset(12, 6.5), const Offset(12, 8.5), stroke);
        canvas.drawLine(const Offset(12, 11), const Offset(12, 13), stroke);
        canvas.drawLine(const Offset(12, 15.5), const Offset(12, 17.5), stroke);
      case CivicGlyph.camera:
        canvas.drawRRect(
          RRect.fromRectAndRadius(
            const Rect.fromLTWH(3, 6.5, 18, 13),
            const Radius.circular(3),
          ),
          stroke,
        );
        canvas.drawPath(
          Path()
            ..moveTo(8.5, 6.5)
            ..lineTo(10, 3.8)
            ..lineTo(14, 3.8)
            ..lineTo(15.5, 6.5),
          stroke,
        );
        canvas.drawCircle(const Offset(12, 13), 3.4, stroke);
        canvas.drawCircle(const Offset(17.6, 9.6), 0.9, fill);
      case CivicGlyph.pin:
        canvas.drawPath(
          Path()
            ..moveTo(12, 21)
            ..cubicTo(12, 21, 5, 15, 5, 10)
            ..arcToPoint(
              const Offset(19, 10),
              radius: const Radius.circular(7),
            )
            ..cubicTo(19, 15, 12, 21, 12, 21)
            ..close(),
          stroke,
        );
        canvas.drawCircle(const Offset(12, 10), 2.4, stroke);
      case CivicGlyph.map:
        canvas.drawPath(
          Path()
            ..moveTo(3.5, 6)
            ..lineTo(9, 3.8)
            ..lineTo(15, 6.2)
            ..lineTo(20.5, 3.8)
            ..lineTo(20.5, 18)
            ..lineTo(15, 20.2)
            ..lineTo(9, 17.8)
            ..lineTo(3.5, 20.2)
            ..close(),
          stroke,
        );
        canvas.drawLine(const Offset(9, 3.8), const Offset(9, 17.8), stroke);
        canvas.drawLine(const Offset(15, 6.2), const Offset(15, 20.2), stroke);
      case CivicGlyph.list:
        canvas.drawLine(const Offset(9, 6.5), const Offset(20, 6.5), stroke);
        canvas.drawLine(const Offset(9, 12), const Offset(20, 12), stroke);
        canvas.drawLine(const Offset(9, 17.5), const Offset(20, 17.5), stroke);
        canvas.drawCircle(const Offset(4.6, 6.5), 1.1, fill);
        canvas.drawCircle(const Offset(4.6, 12), 1.1, fill);
        canvas.drawCircle(const Offset(4.6, 17.5), 1.1, fill);
      case CivicGlyph.bell:
        canvas.drawPath(
          Path()
            ..moveTo(6, 16.5)
            ..lineTo(6, 10.5)
            ..arcToPoint(
              const Offset(18, 10.5),
              radius: const Radius.circular(6),
            )
            ..lineTo(18, 16.5)
            ..lineTo(19.5, 18)
            ..lineTo(4.5, 18)
            ..close(),
          stroke,
        );
        canvas.drawPath(
          Path()
            ..moveTo(10, 20)
            ..quadraticBezierTo(12, 21.6, 14, 20),
          stroke,
        );
      case CivicGlyph.settings:
        canvas.drawCircle(const Offset(12, 12), 3.2, stroke);
        for (int i = 0; i < 8; i++) {
          final double angle = i * math.pi / 4;
          canvas.drawLine(
            Offset(12 + 5.4 * math.cos(angle), 12 + 5.4 * math.sin(angle)),
            Offset(12 + 7.6 * math.cos(angle), 12 + 7.6 * math.sin(angle)),
            stroke,
          );
        }
        canvas.drawCircle(const Offset(12, 12), 7.9, stroke);
      case CivicGlyph.sun:
        canvas.drawCircle(const Offset(12, 12), 4.2, stroke);
        for (int i = 0; i < 8; i++) {
          final double angle = i * math.pi / 4;
          canvas.drawLine(
            Offset(12 + 6.6 * math.cos(angle), 12 + 6.6 * math.sin(angle)),
            Offset(12 + 9 * math.cos(angle), 12 + 9 * math.sin(angle)),
            stroke,
          );
        }
      case CivicGlyph.moon:
        canvas.drawPath(
          Path()
            ..moveTo(15.5, 3.6)
            ..arcToPoint(
              const Offset(15.5, 20.4),
              radius: const Radius.circular(8.4),
              largeArc: true,
              clockwise: false,
            )
            ..arcToPoint(
              const Offset(15.5, 3.6),
              radius: const Radius.circular(6.2),
              clockwise: true,
            ),
          stroke,
        );
      case CivicGlyph.check:
        canvas.drawPath(
          Path()
            ..moveTo(4.5, 12.5)
            ..lineTo(9.5, 17.5)
            ..lineTo(19.5, 6.5),
          stroke,
        );
      case CivicGlyph.chevron:
        canvas.drawPath(
          Path()
            ..moveTo(9.5, 5.5)
            ..lineTo(16, 12)
            ..lineTo(9.5, 18.5),
          stroke,
        );
      case CivicGlyph.clock:
        canvas.drawCircle(const Offset(12, 12), 8.5, stroke);
        canvas.drawLine(const Offset(12, 7.2), const Offset(12, 12.4), stroke);
        canvas.drawLine(const Offset(12, 12.4), const Offset(15.6, 14.6), stroke);
      case CivicGlyph.warning:
        canvas.drawPath(
          Path()
            ..moveTo(12, 4)
            ..lineTo(21, 19.5)
            ..lineTo(3, 19.5)
            ..close(),
          stroke,
        );
        canvas.drawLine(const Offset(12, 9.5), const Offset(12, 14), stroke);
        canvas.drawCircle(const Offset(12, 17), 0.9, fill);
      case CivicGlyph.share:
        canvas.drawPath(
          Path()
            ..moveTo(12, 15.5)
            ..lineTo(12, 3.8)
            ..moveTo(8, 7.6)
            ..lineTo(12, 3.6)
            ..lineTo(16, 7.6),
          stroke,
        );
        canvas.drawPath(
          Path()
            ..moveTo(5, 12)
            ..lineTo(5, 20.5)
            ..lineTo(19, 20.5)
            ..lineTo(19, 12),
          stroke,
        );
      case CivicGlyph.lock:
        canvas.drawRRect(
          RRect.fromRectAndRadius(
            const Rect.fromLTWH(4.5, 10, 15, 11),
            const Radius.circular(3),
          ),
          stroke,
        );
        canvas.drawPath(
          Path()
            ..moveTo(8, 10)
            ..lineTo(8, 7.5)
            ..arcToPoint(
              const Offset(16, 7.5),
              radius: const Radius.circular(4),
            )
            ..lineTo(16, 10),
          stroke,
        );
        canvas.drawCircle(const Offset(12, 15.5), 1.4, fill);
      case CivicGlyph.grid:
        for (int x = 0; x < 3; x++) {
          for (int y = 0; y < 3; y++) {
            canvas.drawRRect(
              RRect.fromRectAndRadius(
                Rect.fromLTWH(4 + x * 6.0, 4 + y * 6.0, 4, 4),
                const Radius.circular(1),
              ),
              stroke,
            );
          }
        }
    }
    canvas.restore();
  }

  @override
  bool shouldRepaint(_GlyphPainter oldDelegate) =>
      oldDelegate.glyph != glyph ||
      oldDelegate.color != color ||
      oldDelegate.strokeWidth != strokeWidth;
}

class _MarkerPainter extends CustomPainter {
  _MarkerPainter(this.shape, this.color);

  final SeverityShape shape;
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final Paint paint = Paint()
      ..color = color
      ..style = PaintingStyle.fill;
    final double w = size.width;
    final double h = size.height;
    switch (shape) {
      case SeverityShape.circle:
        canvas.drawCircle(Offset(w / 2, h / 2), w * 0.36, paint);
      case SeverityShape.diamond:
        canvas.drawPath(
          Path()
            ..moveTo(w / 2, 0)
            ..lineTo(w, h / 2)
            ..lineTo(w / 2, h)
            ..lineTo(0, h / 2)
            ..close(),
          paint,
        );
      case SeverityShape.triangle:
        canvas.drawPath(
          Path()
            ..moveTo(w / 2, 0)
            ..lineTo(w, h)
            ..lineTo(0, h)
            ..close(),
          paint,
        );
      case SeverityShape.bar:
        canvas.drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromLTWH(0, h * 0.18, w, h * 0.64),
            Radius.circular(h * 0.2),
          ),
          paint,
        );
    }
  }

  @override
  bool shouldRepaint(_MarkerPainter oldDelegate) =>
      oldDelegate.shape != shape || oldDelegate.color != color;
}
