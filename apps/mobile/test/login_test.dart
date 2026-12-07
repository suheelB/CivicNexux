import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'support/pump_app.dart';

void main() {
  testWidgets('an invalid phone number shows the localized message', (
    WidgetTester tester,
  ) async {
    await pumpApp(
      tester,
      prefs: <String, Object>{
        'onboarding.language_chosen': true,
        'onboarding.consent_version': testConsentVersion,
      },
    );

    await tester.enterText(find.byKey(const Key('phone_field')), '12345');
    await tester.tap(find.byKey(const Key('send_code')));
    await tester.pumpAndSettle();

    expect(find.text('Enter a valid 10-digit mobile number.'), findsOneWidget);
    expect(find.byKey(const Key('otp_field')), findsNothing);
  });

  testWidgets('the validation message follows the language', (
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

    await tester.enterText(find.byKey(const Key('phone_field')), '12345');
    await tester.tap(find.byKey(const Key('send_code')));
    await tester.pumpAndSettle();

    expect(find.text('ಸರಿಯಾದ 10 ಅಂಕಿಗಳ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ಹಾಕಿ.'), findsOneWidget);
  });
}
