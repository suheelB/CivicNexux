import 'package:material_ui/material_ui.dart';

/// Seed colour for the Civic Nexus palette: a municipal teal.
const Color _seedColor = Color(0xFF0F766E);

/// Build the app theme.
///
/// A single seeded Material 3 theme keeps the citizen app readable for low-end
/// Android devices and legible outdoors (high contrast surfaces).
ThemeData buildAppTheme() {
  final ColorScheme scheme = ColorScheme.fromSeed(seedColor: _seedColor);

  return ThemeData(
    colorScheme: scheme,
    useMaterial3: true,
    scaffoldBackgroundColor: scheme.surface,
    appBarTheme: AppBarTheme(
      backgroundColor: scheme.surface,
      foregroundColor: scheme.onSurface,
      elevation: 0,
      centerTitle: true,
    ),
  );
}
