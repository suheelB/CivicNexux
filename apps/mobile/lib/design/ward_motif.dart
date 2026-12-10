import 'dart:math' as math;

import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:flutter/widgets.dart';

/// Faint ward-grid texture used on the splash screen and empty states only.
///
/// The geometry is a simplified abstraction of Davanagere's 45-ward grid: an
/// irregular lattice of wards around a river bend and two tank edges. It is
/// drawn from fixed data, so it is identical on every device and cheap to paint.
class WardMotif extends StatelessWidget {
  const WardMotif({
    super.key,
    this.color,
    this.opacity = 0.10,
    this.highlightOpacity = 0.30,
    this.highlight = const <int>{7},
  });

  final Color? color;
  final double opacity;

  /// A few wards read slightly stronger, so the motif has a focus.
  final double highlightOpacity;
  final Set<int> highlight;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return ExcludeSemantics(
      child: CustomPaint(
        painter: _WardMotifPainter(
          color: color ?? colors.textPrimary,
          opacity: opacity,
          highlightOpacity: highlightOpacity,
          highlight: highlight,
        ),
      ),
    );
  }
}

class _WardMotifPainter extends CustomPainter {
  _WardMotifPainter({
    required this.color,
    required this.opacity,
    required this.highlightOpacity,
    required this.highlight,
  });

  final Color color;
  final double opacity;
  final double highlightOpacity;
  final Set<int> highlight;

  /// Normalised ward outlines (0..1 on both axes), abstracted from the city's
  /// grid. Each entry is a closed polygon.
  static final List<List<Offset>> _wards = _buildWards();

  static List<List<Offset>> _buildWards() {
    const int columns = 6;
    const int rows = 5;
    final List<List<Offset>> cells = <List<Offset>>[];
    final math.Random jitter = math.Random(7);
    for (int y = 0; y < rows; y++) {
      for (int x = 0; x < columns; x++) {
        final double left = x / columns;
        final double top = y / rows;
        final double w = 1 / columns;
        final double h = 1 / rows;
        // Keep the lattice irregular but stable: jitter is seeded.
        final double dl = (jitter.nextDouble() - 0.5) * w * 0.08;
        final double dt = (jitter.nextDouble() - 0.5) * h * 0.08;
        final double dr = (jitter.nextDouble() - 0.5) * w * 0.08;
        final double db = (jitter.nextDouble() - 0.5) * h * 0.08;
        cells.add(<Offset>[
          Offset(left + w * 0.04 + dl, top + h * 0.04 + dt),
          Offset(left + w * 0.96 + dr, top + h * 0.04 + dt),
          Offset(left + w * 0.96 + dr, top + h * 0.96 + db),
          Offset(left + w * 0.04 + dl, top + h * 0.96 + db),
        ]);
      }
    }
    return cells;
  }

  @override
  void paint(Canvas canvas, Size size) {
    final Path river = Path()
      ..moveTo(size.width * 0.02, size.height * 0.74)
      ..cubicTo(
        size.width * 0.28,
        size.height * 0.66,
        size.width * 0.44,
        size.height * 0.86,
        size.width * 0.72,
        size.height * 0.70,
      )
      ..cubicTo(
        size.width * 0.86,
        size.height * 0.62,
        size.width * 0.93,
        size.height * 0.52,
        size.width * 0.98,
        size.height * 0.50,
      );

    for (int i = 0; i < _wards.length; i++) {
      final List<Offset> cell = _wards[i];
      final bool strong = highlight.contains(i);
      final Paint paint = Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = strong ? 1.2 : 0.9
        ..color = color.withValues(alpha: strong ? highlightOpacity : opacity);
      final Path path = Path()
        ..moveTo(cell.first.dx * size.width, cell.first.dy * size.height);
      for (final Offset point in cell.skip(1)) {
        path.lineTo(point.dx * size.width, point.dy * size.height);
      }
      path.close();
      canvas.drawPath(path, paint);
      if (strong) {
        canvas.drawPath(
          path,
          Paint()
            ..style = PaintingStyle.fill
            ..color = color.withValues(alpha: opacity * 0.5),
        );
      }
    }

    canvas.drawPath(
      river,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.4
        ..color = color.withValues(alpha: highlightOpacity * 0.8),
    );
  }

  @override
  bool shouldRepaint(_WardMotifPainter oldDelegate) =>
      oldDelegate.color != color ||
      oldDelegate.opacity != opacity ||
      oldDelegate.highlightOpacity != highlightOpacity ||
      oldDelegate.highlight != highlight;
}
