import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'support/pump_app.dart';

void main() {
  testWidgets('home shows the report button and three categories', (
    WidgetTester tester,
  ) async {
    await pumpApp(tester, prefs: signedInPrefs());

    expect(find.byKey(const Key('report_problem')), findsOneWidget);
    expect(find.text('Report a problem'), findsWidgets);
    expect(find.byKey(const Key('category_pothole')), findsOneWidget);
    expect(find.byKey(const Key('category_garbage')), findsOneWidget);
    expect(find.byKey(const Key('category_drainage')), findsOneWidget);
    expect(find.text('Pothole'), findsOneWidget);
    expect(find.text('Garbage'), findsOneWidget);
    expect(find.text('Drainage / water logging'), findsOneWidget);
  });

  testWidgets('the report button is a large tap target', (
    WidgetTester tester,
  ) async {
    await pumpApp(tester, prefs: signedInPrefs());

    final Size size = tester.getSize(find.byKey(const Key('report_problem')));
    expect(size.height, greaterThanOrEqualTo(56));
  });

  testWidgets('switching language in settings updates the home screen', (
    WidgetTester tester,
  ) async {
    await pumpApp(tester, prefs: signedInPrefs());

    await tester.tap(find.byKey(const Key('settings_button')));
    await tester.pumpAndSettle();
    expect(find.text('Settings'), findsWidgets);

    await tester.tap(find.byKey(const Key('settings_language_kn')));
    await tester.pumpAndSettle();

    expect(find.text('ಸೆಟ್ಟಿಂಗ್‌ಗಳು'), findsWidgets);
    expect(find.text('ನನ್ನ ಮಾಹಿತಿ ಅಳಿಸಿ'), findsOneWidget);

    // The Material widgets live in material_ui, so `pageBack()` cannot find
    // their back button; pop the router's navigator directly instead.
    tester.state<NavigatorState>(find.byType(Navigator).first).pop();
    await tester.pumpAndSettle();

    expect(find.text('ಸಮಸ್ಯೆ ತಿಳಿಸಿ'), findsWidgets);
    expect(find.text('ಗುಂಡಿ'), findsOneWidget);
    expect(find.text('Report a problem'), findsNothing);
  });

  testWidgets('signing out returns to the login screen', (
    WidgetTester tester,
  ) async {
    await pumpApp(tester, prefs: signedInPrefs());

    await tester.tap(find.byKey(const Key('settings_button')));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('sign_out')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('phone_field')), findsOneWidget);
  });
}
