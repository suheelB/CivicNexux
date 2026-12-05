import 'package:civic_nexus/app.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

/// Pumps the real app inside a ProviderScope, exactly as `main.dart` does.
Future<void> pumpApp(WidgetTester tester) async {
  await tester.pumpWidget(const ProviderScope(child: CivicNexusApp()));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('shows Civic Nexus in English by default', (WidgetTester tester) async {
    await pumpApp(tester);

    expect(find.text('Civic Nexus'), findsWidgets);
    expect(find.text('Davanagere City Corporation · 45 wards'), findsOneWidget);
    expect(find.text('ಸಿವಿಕ್ ನೆಕ್ಸಸ್'), findsNothing);
  });

  testWidgets('toggles to Kannada and back to English', (WidgetTester tester) async {
    await pumpApp(tester);

    await tester.tap(find.byKey(const Key('language_toggle')));
    await tester.pumpAndSettle();

    expect(find.text('ಸಿವಿಕ್ ನೆಕ್ಸಸ್'), findsWidgets);
    expect(find.text('ದಾವಣಗೆರೆ ಮಹಾನಗರ ಪಾಲಿಕೆ · 45 ವಾರ್ಡ್‌ಗಳು'), findsOneWidget);
    expect(find.text('Civic Nexus'), findsNothing);

    await tester.tap(find.byKey(const Key('language_toggle')));
    await tester.pumpAndSettle();

    expect(find.text('Civic Nexus'), findsWidgets);
    expect(find.text('ಸಿವಿಕ್ ನೆಕ್ಸಸ್'), findsNothing);
  });

  testWidgets('toggle label offers the other language', (WidgetTester tester) async {
    await pumpApp(tester);

    expect(find.text('ಕನ್ನಡ'), findsOneWidget);

    await tester.tap(find.byKey(const Key('language_toggle')));
    await tester.pumpAndSettle();

    expect(find.text('English'), findsOneWidget);
  });
}
