import 'package:civic_nexus/core/storage/preferences.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// Font families bundled under `assets/fonts` (no runtime network fetch).
abstract final class CivicFonts {
  static const String sans = 'CivicSans';

  /// Kannada fallback: the same humanist family, full Kannada coverage.
  static const String sansKannada = 'CivicSansKn';
  static const String mono = 'CivicMono';

  static const List<String> sansFallback = <String>[sansKannada];
}

/// Builds the type scale. Kannada needs about 12% more line-height than Latin,
/// so every style carries the taller leading and both scripts share it.
TextTheme buildCivicTextTheme(CivicColors colors) {
  TextStyle sans(
    double size,
    FontWeight weight,
    double height,
    Color color, {
    double tracking = 0,
  }) {
    return TextStyle(
      fontFamily: CivicFonts.sans,
      fontFamilyFallback: CivicFonts.sansFallback,
      fontSize: size,
      fontWeight: weight,
      height: height,
      letterSpacing: tracking,
      color: color,
    );
  }

  final TextStyle display = sans(
    CivicTypeSize.display,
    FontWeight.w700,
    1.12,
    colors.textPrimary,
    tracking: -1.0,
  );
  final TextStyle title = sans(
    CivicTypeSize.title,
    FontWeight.w700,
    1.22,
    colors.textPrimary,
    tracking: -0.4,
  );
  final TextStyle body = sans(
    CivicTypeSize.body,
    FontWeight.w400,
    1.55,
    colors.textPrimary,
  );
  final TextStyle label = sans(
    CivicTypeSize.label,
    FontWeight.w500,
    1.45,
    colors.textSecondary,
  );
  final TextStyle caption = sans(
    CivicTypeSize.caption,
    FontWeight.w400,
    1.5,
    colors.textSecondary,
  );
  return TextTheme(
    displayLarge: display,
    displayMedium: display.copyWith(fontSize: 28),
    titleLarge: title,
    titleMedium: label.copyWith(
      fontSize: 16,
      fontWeight: FontWeight.w600,
      color: colors.textPrimary,
    ),
    titleSmall: caption.copyWith(
      fontWeight: FontWeight.w600,
      color: colors.textPrimary,
      letterSpacing: 0.6,
    ),
    bodyLarge: body,
    bodyMedium: body.copyWith(fontSize: 14),
    bodySmall: caption,
    labelLarge: label.copyWith(fontSize: 15, color: colors.textPrimary),
    labelMedium: label,
    labelSmall: caption.copyWith(fontSize: 11, letterSpacing: 0.8),
  );
}

/// Builds the Material theme from a palette. Widgets under `lib/design` do not
/// rely on Material defaults, but stock widgets still get coherent colours.
ThemeData buildCivicTheme(CivicColors colors) {
  final bool dark = colors.brightness == Brightness.dark;
  final ColorScheme scheme = ColorScheme(
    brightness: colors.brightness,
    primary: colors.accent,
    onPrimary: colors.accentOn,
    primaryContainer: colors.surfaceRaised,
    onPrimaryContainer: colors.textPrimary,
    secondary: colors.accentText,
    onSecondary: colors.bg,
    secondaryContainer: colors.surface,
    onSecondaryContainer: colors.textPrimary,
    tertiary: colors.success,
    onTertiary: colors.bg,
    error: colors.danger,
    onError: colors.bg,
    surface: colors.bg,
    onSurface: colors.textPrimary,
    surfaceContainerHighest: colors.surfaceRaised,
    onSurfaceVariant: colors.textSecondary,
    outline: colors.border,
    outlineVariant: colors.border,
    shadow: const Color(0xFF000000),
    scrim: colors.scrim,
    inverseSurface: colors.textPrimary,
    onInverseSurface: colors.bg,
    inversePrimary: colors.accentText,
  );

  return ThemeData(
    useMaterial3: true,
    brightness: colors.brightness,
    colorScheme: scheme,
    scaffoldBackgroundColor: colors.bg,
    canvasColor: colors.bg,
    dividerColor: colors.border,
    splashFactory: NoSplash.splashFactory,
    highlightColor: const Color(0x00000000),
    textTheme: buildCivicTextTheme(colors),
    appBarTheme: AppBarTheme(
      // The aurora is the background, so the bar must not paint over it.
      backgroundColor: const Color(0x00000000),
      foregroundColor: colors.textPrimary,
      surfaceTintColor: const Color(0x00000000),
      elevation: 0,
      scrolledUnderElevation: 0,
      centerTitle: false,
      titleTextStyle: buildCivicTextTheme(colors).titleLarge,
    ),
    snackBarTheme: SnackBarThemeData(
      backgroundColor: colors.surfaceRaised,
      contentTextStyle: buildCivicTextTheme(colors).bodyMedium,
      behavior: SnackBarBehavior.floating,
      elevation: 0,
      shape: const RoundedRectangleBorder(borderRadius: CivicRadius.mdAll),
    ),
    dialogTheme: DialogThemeData(
      backgroundColor: colors.surfaceRaised,
      surfaceTintColor: const Color(0x00000000),
      shape: const RoundedRectangleBorder(borderRadius: CivicRadius.lgAll),
    ),
    bottomSheetTheme: BottomSheetThemeData(
      backgroundColor: colors.surfaceRaised,
      surfaceTintColor: const Color(0x00000000),
      showDragHandle: false,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(CivicRadius.lg)),
      ),
    ),
    textSelectionTheme: TextSelectionThemeData(
      cursorColor: colors.accentText,
      selectionColor: colors.accent.withValues(alpha: dark ? 0.35 : 0.30),
      selectionHandleColor: colors.accent,
    ),
    iconTheme: IconThemeData(color: colors.textSecondary),
    dividerTheme: DividerThemeData(color: colors.border, thickness: 1),
    // Inputs are soft filled wells, never boxed stock fields.
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: colors.surfaceRaised,
      contentPadding: const EdgeInsets.symmetric(
        horizontal: CivicSpace.l,
        vertical: CivicSpace.l,
      ),
      labelStyle: TextStyle(
        fontFamily: CivicFonts.sans,
        fontFamilyFallback: CivicFonts.sansFallback,
        fontSize: 14,
        color: colors.textSecondary,
      ),
      hintStyle: TextStyle(
        fontFamily: CivicFonts.sans,
        fontFamilyFallback: CivicFonts.sansFallback,
        fontSize: 15,
        color: colors.textSecondary.withValues(alpha: 0.8),
      ),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(CivicRadius.md),
        borderSide: BorderSide(color: colors.border),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(CivicRadius.md),
        borderSide: BorderSide(color: colors.border),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(CivicRadius.md),
        borderSide: BorderSide(color: colors.accentText, width: 1.5),
      ),
      errorBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(CivicRadius.md),
        borderSide: BorderSide(color: colors.danger),
      ),
      counterStyle: TextStyle(
        fontFamily: CivicFonts.mono,
        fontSize: 11,
        color: colors.textSecondary,
        fontFeatures: const <FontFeature>[FontFeature.tabularFigures()],
      ),
    ),
    // Stock buttons keep the same pill shape as CivicButton so a mixed screen
    // never shows two different action languages.
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: colors.accent,
        foregroundColor: colors.accentOn,
        disabledBackgroundColor: colors.surface,
        disabledForegroundColor: colors.textSecondary,
        minimumSize: const Size(64, 56),
        elevation: 0,
        shape: const RoundedRectangleBorder(borderRadius: CivicRadius.full),
        textStyle: TextStyle(
          fontFamily: CivicFonts.sans,
          fontFamilyFallback: CivicFonts.sansFallback,
          fontSize: 17,
          fontWeight: FontWeight.w600,
        ),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: colors.textPrimary,
        minimumSize: const Size(64, 48),
        side: BorderSide(color: colors.border),
        shape: const RoundedRectangleBorder(borderRadius: CivicRadius.full),
        textStyle: TextStyle(
          fontFamily: CivicFonts.sans,
          fontFamilyFallback: CivicFonts.sansFallback,
          fontSize: 15,
          fontWeight: FontWeight.w600,
        ),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: colors.accentText,
        textStyle: TextStyle(
          fontFamily: CivicFonts.sans,
          fontFamilyFallback: CivicFonts.sansFallback,
          fontSize: 15,
          fontWeight: FontWeight.w600,
        ),
      ),
    ),
    cardTheme: CardThemeData(
      color: colors.surface,
      surfaceTintColor: const Color(0x00000000),
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: CivicRadius.lgAll,
        side: BorderSide(color: colors.border),
      ),
    ),
    pageTransitionsTheme: const PageTransitionsTheme(
      builders: <TargetPlatform, PageTransitionsBuilder>{
        TargetPlatform.android: FadeForwardsPageTransitionsBuilder(),
        TargetPlatform.iOS: FadeForwardsPageTransitionsBuilder(),
        TargetPlatform.macOS: FadeForwardsPageTransitionsBuilder(),
        TargetPlatform.windows: FadeForwardsPageTransitionsBuilder(),
        TargetPlatform.linux: FadeForwardsPageTransitionsBuilder(),
      },
    ),
  );
}

/// Theme preference: follow the phone, or force night/day.
class AppThemeController extends Notifier<ThemeMode> {
  static const String _key = 'theme_mode';

  @override
  ThemeMode build() {
    final String? stored = ref
        .read(sharedPreferencesProvider)
        .getString(_key);
    return switch (stored) {
      'light' => ThemeMode.light,
      'dark' => ThemeMode.dark,
      _ => ThemeMode.system,
    };
  }

  /// Store [mode] and apply it immediately.
  Future<void> setMode(ThemeMode mode) async {
    state = mode;
    await ref
        .read(sharedPreferencesProvider)
        .setString(_key, switch (mode) {
          ThemeMode.light => 'light',
          ThemeMode.dark => 'dark',
          ThemeMode.system => 'system',
        });
  }

  /// Cycle system -> night -> day -> system.
  Future<void> cycle() => setMode(switch (state) {
    ThemeMode.system => ThemeMode.dark,
    ThemeMode.dark => ThemeMode.light,
    ThemeMode.light => ThemeMode.system,
  });
}

/// Active theme mode for the whole app.
final NotifierProvider<AppThemeController, ThemeMode> appThemeProvider =
    NotifierProvider<AppThemeController, ThemeMode>(AppThemeController.new);

/// Manual reduce-motion switch. The OS setting is honoured on top of this, so
/// motion stops when either one asks for it.
class ReduceMotionController extends Notifier<bool> {
  static const String _key = 'reduce_motion';

  @override
  bool build() => ref.read(sharedPreferencesProvider).getBool(_key) ?? false;

  /// Turn the switch on or off and remember the choice.
  Future<void> setEnabled(bool value) async {
    state = value;
    await ref.read(sharedPreferencesProvider).setBool(_key, value);
  }

  /// Flip the switch.
  Future<void> toggle() => setEnabled(!state);
}

/// In-app reduce-motion preference.
final NotifierProvider<ReduceMotionController, bool> reduceMotionProvider =
    NotifierProvider<ReduceMotionController, bool>(ReduceMotionController.new);

/// "Lite effects": drops blur and extra layers for 2 GB phones. It can be
/// switched on manually, and the OS reduce-motion setting implies it.
class LiteEffectsController extends Notifier<bool> {
  static const String _key = 'lite_effects';

  @override
  bool build() => ref.read(sharedPreferencesProvider).getBool(_key) ?? false;

  /// Store and apply the flag.
  Future<void> setEnabled(bool value) async {
    state = value;
    await ref.read(sharedPreferencesProvider).setBool(_key, value);
  }

  /// Flip the flag.
  Future<void> toggle() => setEnabled(!state);
}

/// Lite-effects preference.
final NotifierProvider<LiteEffectsController, bool> liteEffectsProvider =
    NotifierProvider<LiteEffectsController, bool>(LiteEffectsController.new);

/// Light haptic for selections.
Future<void> hapticTick() => HapticFeedback.selectionClick();

/// Medium haptic for submitting an action.
Future<void> hapticSubmit() => HapticFeedback.mediumImpact();

/// Error buzz for failed actions.
Future<void> hapticError() => HapticFeedback.heavyImpact();
