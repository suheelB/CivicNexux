import 'package:civic_nexus/app.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

/// Smoke test for the root widget: the app boots inside a ProviderScope (exactly
/// as `main.dart` does), shows its name and the language toggle, and throws
/// nothing while pumping.
///
/// Keep this file. `flutter create --platforms=android,ios .` rewrites
/// `test/widget_test.dart` with the stock counter template, which references a
/// `MyApp` class this app does not have and breaks the whole test bundle.
void main() {
  testWidgets('boots the home screen with the app name and language toggle', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(const ProviderScope(child: CivicNexusApp()));
    await tester.pumpAndSettle();

    expect(find.text('Civic Nexus'), findsWidgets);
    expect(find.byKey(const Key('language_toggle')), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
