/// One source of truth for the Civic Nexus design system.
///
/// Direction: "midnight aurora" — a deep plum night, one electric-violet action,
/// and soft coral/mint light that behaves like a civic signal in the sky. It is
/// futuristic without becoming a sci-fi dashboard: text stays calm, information
/// stays legible, and the aurora is the only decoration.
///
/// Nothing in the app should invent a colour, spacing value, radius or duration:
/// read it from here. Roles are semantic so a palette swap never changes meaning.
///
/// Contrast ratios for every role pair that carries text are asserted in
/// `test/design/contrast_test.dart` and listed in `/docs/DESIGN.md`.
library;

import 'package:flutter/widgets.dart';

/// Severity of a reported problem. Colour alone never carries the meaning: each
/// level also has a distinct marker shape (see [SeverityShape]).
enum Severity { low, medium, high, critical }

/// Marker shapes used by the severity meter and chip, so colour-blind citizens
/// can still tell levels apart.
enum SeverityShape { triangle, diamond, circle, bar }

/// The palette for one brightness. Fields are roles, not raw colours.
@immutable
class CivicColors {
  const CivicColors({
    required this.brightness,
    required this.bg,
    required this.surface,
    required this.surfaceRaised,
    required this.border,
    required this.textPrimary,
    required this.textSecondary,
    required this.accent,
    required this.accentOn,
    required this.accentText,
    required this.success,
    required this.warning,
    required this.danger,
    required this.severityLow,
    required this.severityMedium,
    required this.severityHigh,
    required this.severityCritical,
    required this.glow,
    required this.scrim,
  });

  /// Which theme this palette belongs to.
  final Brightness brightness;

  /// App background: deep plum night, or a pale lilac paper in daylight.
  final Color bg;

  /// A flat panel that sits on [bg].
  final Color surface;

  /// A panel raised above [surface]; also used for sheets and cards on top.
  final Color surfaceRaised;

  /// 1px hairline border.
  final Color border;

  /// Primary text on [bg] and [surface].
  final Color textPrimary;

  /// Secondary text, captions, inactive labels.
  final Color textSecondary;

  /// The single signature accent: an electric violet used for the primary
  /// action. White text sits on it at 7:1 or better.
  final Color accent;

  /// Text and glyphs drawn on top of [accent].
  final Color accentOn;

  /// Accent as light text on [bg] (the fill accent is too dark to read as text).
  final Color accentText;

  final Color success;
  final Color warning;
  final Color danger;

  /// Severity ramp, low to critical. Shapes differentiate these too.
  final Color severityLow;
  final Color severityMedium;
  final Color severityHigh;
  final Color severityCritical;

  /// The only colour allowed in a glow, and only for the primary action and
  /// live-status elements.
  final Color glow;

  /// Modal scrim.
  final Color scrim;

  /// Colour for a severity level.
  Color severity(Severity value) => switch (value) {
    Severity.low => severityLow,
    Severity.medium => severityMedium,
    Severity.high => severityHigh,
    Severity.critical => severityCritical,
  };

  /// Shape for a severity level: never colour alone.
  static SeverityShape shapeOf(Severity value) => switch (value) {
    Severity.low => SeverityShape.circle,
    Severity.medium => SeverityShape.diamond,
    Severity.high => SeverityShape.triangle,
    Severity.critical => SeverityShape.bar,
  };

  /// Deep plum night palette (default).
  static const CivicColors dark = CivicColors(
    brightness: Brightness.dark,
    bg: Color(0xFF08070E),
    surface: Color(0xFF121020),
    surfaceRaised: Color(0xFF1A1729),
    border: Color(0xFF2C2742),
    textPrimary: Color(0xFFF6F3FF),
    textSecondary: Color(0xFFB4ACD2),
    accent: Color(0xFF4F2FC9),
    accentOn: Color(0xFFF7F3FF),
    accentText: Color(0xFFC3B1FF),
    success: Color(0xFF6FE9C2),
    warning: Color(0xFFFFC96B),
    danger: Color(0xFFFF8E9E),
    severityLow: Color(0xFF7DD3FC),
    severityMedium: Color(0xFFFFC96B),
    severityHigh: Color(0xFFFFA072),
    severityCritical: Color(0xFFFF6F91),
    glow: Color(0x66C3B1FF),
    scrim: Color(0xE608070E),
  );

  /// Daylight palette for direct sunlight: near-black text on lilac paper.
  /// The accent is deeper so white button text still reaches 7:1.
  static const CivicColors light = CivicColors(
    brightness: Brightness.light,
    bg: Color(0xFFF4F2FC),
    surface: Color(0xFFFFFFFF),
    surfaceRaised: Color(0xFFFDFCFF),
    border: Color(0xFFDAD3EE),
    textPrimary: Color(0xFF140C2E),
    textSecondary: Color(0xFF574E78),
    accent: Color(0xFF4B2EBF),
    accentOn: Color(0xFFFFFFFF),
    accentText: Color(0xFF4B2EBF),
    success: Color(0xFF0B7A57),
    warning: Color(0xFF7A5200),
    danger: Color(0xFFB4232E),
    severityLow: Color(0xFF0A6091),
    severityMedium: Color(0xFF7A5200),
    severityHigh: Color(0xFF9C4308),
    severityCritical: Color(0xFFAE0F3D),
    glow: Color(0x3D4B2EBF),
    scrim: Color(0x99090712),
  );
}

/// 4pt spacing grid. Density varies deliberately: tight data rows, generous
/// hero areas.
abstract final class CivicSpace {
  static const double xxs = 2;
  static const double xs = 4;
  static const double s = 8;
  static const double m = 12;
  static const double l = 16;
  static const double xl = 24;
  static const double xxl = 32;
  static const double xxxl = 48;

  /// Minimum touch target enforced by every interactive component.
  static const double touchTarget = 48;
}

/// Corner radii. `full` is used for pills and switches.
abstract final class CivicRadius {
  static const double sm = 8;
  static const double md = 14;
  static const double lg = 22;

  static const BorderRadius smAll = BorderRadius.all(Radius.circular(sm));
  static const BorderRadius mdAll = BorderRadius.all(Radius.circular(md));
  static const BorderRadius lgAll = BorderRadius.all(Radius.circular(lg));
  static const BorderRadius full = BorderRadius.all(Radius.circular(999));
}

/// The type scale, in logical pixels. The display step is deliberately large:
/// the headline is the main visual event on every screen.
abstract final class CivicTypeSize {
  static const double display = 40;
  static const double title = 26;
  static const double body = 16;
  static const double label = 14;
  static const double caption = 12;
  static const double mono = 13;
}

/// Honours the accent's single-use rule and the layering model: borders and
/// tonal shifts first, shadows last.
abstract final class CivicElevation {
  /// A hairline border is the default divider.
  static const double hairline = 1;

  /// Soft inner highlight on raised panels.
  static const Offset innerHighlightOffset = Offset(0, 1);

  /// Rarely used; never stacked.
  static const List<BoxShadow> panel = <BoxShadow>[
    BoxShadow(color: Color(0x1A000000), blurRadius: 24, offset: Offset(0, 10)),
  ];
}

/// Motion tokens. All animation code reads durations from here so the global
/// "reduce motion" switch can collapse them to zero.
abstract final class CivicDuration {
  static const Duration fast = Duration(milliseconds: 120);
  static const Duration base = Duration(milliseconds: 220);
  static const Duration slow = Duration(milliseconds: 380);
  static const Duration intro = Duration(milliseconds: 1200);
}

/// Easings: standard for state changes, emphasised for entrances, spring for
/// direct manipulation (toggles, press release).
abstract final class CivicCurves {
  static const Curve standard = Cubic(0.2, 0, 0, 1);
  static const Curve emphasised = Cubic(0.05, 0.7, 0.1, 1);
  static const Curve exit = Cubic(0.3, 0, 0.8, 0.15);
}

/// Physical description for spring-driven interaction.
abstract final class CivicSprings {
  static const SpringDescription press = SpringDescription(
    mass: 0.6,
    stiffness: 420,
    damping: 26,
  );

  static const SpringDescription thumb = SpringDescription(
    mass: 0.8,
    stiffness: 300,
    damping: 24,
  );
}

/// The five background elevations a surface can sit at.
enum CivicLift { ground, panel, raised, overlay }
