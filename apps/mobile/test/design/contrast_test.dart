import 'dart:math' as math;

import 'package:civic_nexus/design/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

/// WCAG 2.1 relative luminance for an opaque colour.
double _luminance(Color color) {
  double channel(double value) {
    return value <= 0.03928
        ? value / 12.92
        : math.pow((value + 0.055) / 1.055, 2.4).toDouble();
  }

  return 0.2126 * channel(color.r) +
      0.7152 * channel(color.g) +
      0.0722 * channel(color.b);
}

/// WCAG contrast ratio between two opaque colours.
double contrastRatio(Color a, Color b) {
  final double la = _luminance(a);
  final double lb = _luminance(b);
  final double lighter = math.max(la, lb);
  final double darker = math.min(la, lb);
  return (lighter + 0.05) / (darker + 0.05);
}

void main() {
  group('Civic Instrument contrast (WCAG 2.1)', () {
    for (final CivicColors palette in <CivicColors>[
      CivicColors.dark,
      CivicColors.light,
    ]) {
      final String name =
          palette.brightness == Brightness.dark ? 'dark' : 'light';

      // Pairs that carry text, with the minimum ratio each must reach.
      final Map<String, (Color, Color, double)> pairs =
          <String, (Color, Color, double)>{
        'text-primary on bg': (palette.textPrimary, palette.bg, 7.0),
        'text-primary on surface': (
          palette.textPrimary,
          palette.surface,
          7.0,
        ),
        'text-secondary on bg': (palette.textSecondary, palette.bg, 4.5),
        'text-secondary on surface': (
          palette.textSecondary,
          palette.surface,
          4.5,
        ),
        'accent-text on bg': (palette.accentText, palette.bg, 4.5),
        'accent-on on accent': (palette.accentOn, palette.accent, 7.0),
        'success on surface': (palette.success, palette.surface, 4.5),
        'warning on surface': (palette.warning, palette.surface, 4.5),
        'danger on surface': (palette.danger, palette.surface, 4.5),
        'severity-low on surface': (palette.severityLow, palette.surface, 3.0),
        'severity-medium on surface': (
          palette.severityMedium,
          palette.surface,
          3.0,
        ),
        'severity-high on surface': (
          palette.severityHigh,
          palette.surface,
          3.0,
        ),
        'severity-critical on surface': (
          palette.severityCritical,
          palette.surface,
          3.0,
        ),
      };

      for (final MapEntry<String, (Color, Color, double)> entry
          in pairs.entries) {
        final (Color foreground, Color background, double minimum) =
            entry.value;
        test('$name: ${entry.key} is at least $minimum:1', () {
          final double ratio = contrastRatio(foreground, background);
          // ignore: avoid_print
          print(
            '$name | ${entry.key} | ${ratio.toStringAsFixed(2)}:1 '
            '(min ${minimum.toStringAsFixed(1)})',
          );
          expect(ratio, greaterThanOrEqualTo(minimum));
        });
      }
    }
  });
}
