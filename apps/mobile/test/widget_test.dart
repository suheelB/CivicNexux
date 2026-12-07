import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support/pump_app.dart';

/// Smoke test: the app boots, leaves the splash screen and lands on the language
/// picker for a first-run citizen.
void main() {
  testWidgets('boots through the splash to the language picker', (
    WidgetTester tester,
  ) async {
    await pumpApp(tester);

    expect(find.byKey(const Key('language_continue')), findsOneWidget);
    expect(find.text('Choose your language'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
