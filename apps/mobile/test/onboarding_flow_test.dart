import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'support/pump_app.dart';

void main() {
  testWidgets('language picker lists Kannada first and switches every string', (
    WidgetTester tester,
  ) async {
    await pumpApp(tester);

    expect(find.text('Choose your language'), findsOneWidget);
    expect(find.byKey(const Key('language_option_kn')), findsOneWidget);

    // Kannada is the first option on screen.
    final Offset kannada = tester.getTopLeft(
      find.byKey(const Key('language_option_kn')),
    );
    final Offset english = tester.getTopLeft(
      find.byKey(const Key('language_option_en')),
    );
    expect(kannada.dy, lessThan(english.dy));

    await tester.tap(find.byKey(const Key('language_option_kn')));
    await tester.pumpAndSettle();

    expect(find.text('ನಿಮ್ಮ ಭಾಷೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ'), findsOneWidget);
    expect(find.text('Choose your language'), findsNothing);
    expect(find.text('ಮುಂದುವರಿಸಿ'), findsOneWidget);

    await tester.tap(find.byKey(const Key('language_option_en')));
    await tester.pumpAndSettle();

    expect(find.text('Choose your language'), findsOneWidget);
    expect(find.text('ನಿಮ್ಮ ಭಾಷೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ'), findsNothing);
  });

  testWidgets('continuing from the picker opens the consent gate', (
    WidgetTester tester,
  ) async {
    await pumpApp(tester);

    await tester.tap(find.byKey(const Key('language_continue')));
    await tester.pumpAndSettle();

    expect(find.text('Before you start'), findsOneWidget);
    expect(find.text('I agree and continue'), findsOneWidget);

    // The accept button is disabled until the checkbox is ticked.
    final Finder accept = find.byKey(const Key('consent_accept'));
    expect(tester.widget<FilledButton>(accept).onPressed, isNull);

    await tester.ensureVisible(find.byKey(const Key('consent_checkbox')));
    await tester.tap(find.byKey(const Key('consent_checkbox')));
    await tester.pumpAndSettle();

    expect(tester.widget<FilledButton>(accept).onPressed, isNotNull);

    await tester.tap(accept);
    await tester.pumpAndSettle();

    // Consent done, not signed in: the login screen is next.
    expect(find.byKey(const Key('phone_field')), findsOneWidget);
    expect(find.text('Sign in with your phone'), findsOneWidget);
  });

  testWidgets('a returning citizen skips language and consent', (
    WidgetTester tester,
  ) async {
    await pumpApp(
      tester,
      prefs: <String, Object>{
        'locale_code': 'kn',
        'onboarding.language_chosen': true,
        'onboarding.consent_version': testConsentVersion,
      },
    );

    expect(find.byKey(const Key('phone_field')), findsOneWidget);
    expect(find.text('ಮೊಬೈಲ್ ಸಂಖ್ಯೆಯಿಂದ ಒಳಗೆ ಬನ್ನಿ'), findsOneWidget);
  });
}
