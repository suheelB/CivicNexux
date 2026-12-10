import 'package:civic_nexus/core/storage/preferences.dart';
import 'package:civic_nexus/design/components/civic_button.dart';
import 'package:civic_nexus/design/components/civic_category_tile.dart';
import 'package:civic_nexus/design/components/civic_complaint_card.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_severity.dart';
import 'package:civic_nexus/design/components/civic_states.dart';
import 'package:civic_nexus/design/components/civic_toggles.dart';
import 'package:civic_nexus/design/motion.dart';
import 'package:civic_nexus/design/theme.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/features/dev/gallery_page.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:cupertino_ui/cupertino_ui.dart' show GlobalCupertinoLocalizations;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Pumps one component inside a real MaterialApp so localisations, theme and
/// motion scope behave exactly as they do in the app.
Future<void> pumpComponent(
  WidgetTester tester,
  Widget child, {
  Locale locale = const Locale('en'),
  CivicColors colors = CivicColors.dark,
}) async {
  await tester.pumpWidget(
    MaterialApp(
      locale: locale,
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: <LocalizationsDelegate<dynamic>>[
        ...AppLocalizations.localizationsDelegates,
        GlobalMaterialLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      theme: buildCivicTheme(colors),
      home: CivicMotionScope(
        data: const CivicMotionData(animate: false),
        child: CivicEffectsScope(
          lite: false,
          child: Scaffold(body: Center(child: child)),
        ),
      ),
    ),
  );
  await tester.pump();
}

void main() {
  group('CivicButton', () {
    testWidgets('primary fires on tap and exposes its label', (
      WidgetTester tester,
    ) async {
      int taps = 0;
      await pumpComponent(
        tester,
        CivicButton(label: 'Send report', onPressed: () => taps++),
      );

      expect(find.text('Send report'), findsOneWidget);
      await tester.tap(find.text('Send report'));
      await tester.pump();
      expect(taps, 1);
    });

    testWidgets('loading replaces the label with a progress ring', (
      WidgetTester tester,
    ) async {
      await pumpComponent(
        tester,
        const CivicButton(label: 'Send report', loading: true, onPressed: null),
      );

      // The label morphed into our own progress ring.
      expect(find.byKey(const ValueKey<String>('loading')), findsOneWidget);
      expect(find.text('Send report'), findsNothing);
    });

    testWidgets('disabled button explains itself', (
      WidgetTester tester,
    ) async {
      int taps = 0;
      await pumpComponent(
        tester,
        CivicButton(
          label: 'Send report',
          disabledReason: 'Add a photo first.',
          onPressed: null,
        ),
      );

      await tester.tap(find.text('Send report'));
      await tester.pump();
      expect(taps, 0);
      expect(find.byTooltip('Add a photo first.'), findsOneWidget);
    });
  });

  group('CivicLanguageToggle', () {
    testWidgets('shows both labels and reports the choice', (
      WidgetTester tester,
    ) async {
      bool? chosen;
      await pumpComponent(
        tester,
        CivicLanguageToggle(
          kannadaSelected: false,
          semanticLabel: 'Language',
          onChanged: (bool value) => chosen = value,
        ),
      );

      expect(find.text('ಕನ್ನಡ'), findsOneWidget);
      expect(find.text('EN'), findsOneWidget);

      await tester.tap(find.text('ಕನ್ನಡ'));
      await tester.pump();
      expect(chosen, isTrue);
    });
  });

  group('CivicSwitch', () {
    testWidgets('reports a toggle', (WidgetTester tester) async {
      bool? value;
      await pumpComponent(
        tester,
        CivicSwitch(
          value: false,
          semanticLabel: 'Reduce motion',
          onChanged: (bool next) => value = next,
        ),
      );

      await tester.tap(find.byType(CivicSwitch));
      await tester.pump();
      expect(value, isTrue);
    });
  });

  group('CivicSeverityMeter', () {
    testWidgets('shows the level, score and a shape per step', (
      WidgetTester tester,
    ) async {
      await pumpComponent(
        tester,
        const CivicSeverityMeter(
          severity: Severity.high,
          score: 72,
          label: 'High',
        ),
      );

      expect(find.text('High'), findsOneWidget);
      expect(find.text('72'), findsOneWidget);
      // One marker per step plus the marker in the legend row.
      expect(find.byType(SeverityMarker), findsNWidgets(5));
    });
  });

  group('CivicCategoryTile', () {
    testWidgets('marks the selected tile and calls back', (
      WidgetTester tester,
    ) async {
      final SemanticsHandle semantics = tester.ensureSemantics();
      int taps = 0;
      await pumpComponent(
        tester,
        CivicCategoryTile(
          glyph: CivicGlyph.pothole,
          label: 'Pothole',
          secondaryLabel: 'ಗುಂಡಿ',
          selected: true,
          onTap: () => taps++,
        ),
      );

      expect(find.bySemanticsLabel('Pothole, ಗುಂಡಿ'), findsOneWidget);
      // The category glyph plus the selected-state check corner.
      expect(find.byType(CivicIcon), findsNWidgets(2));
      await tester.tap(find.text('Pothole'));
      await tester.pump();
      expect(taps, 1);
      semantics.dispose();
    });
  });

  group('CivicComplaintCard', () {
    testWidgets('shows ID, ward and SLA, and swiping upvotes', (
      WidgetTester tester,
    ) async {
      int upvotes = 0;
      await pumpComponent(
        tester,
        CivicComplaintCard(
          complaintId: 'DVG-1041',
          title: 'Pothole',
          statusLabel: 'Sent to a department',
          wardLabel: 'W01',
          slaLabel: 'Due in 6 h',
          slaProgress: 0.4,
          onUpvote: () => upvotes++,
          onReopen: () {},
        ),
      );

      expect(find.text('DVG-1041'), findsOneWidget);
      expect(find.text('W01'), findsOneWidget);
      expect(find.text('Due in 6 h'), findsOneWidget);

      await tester.drag(find.byType(CivicComplaintCard), const Offset(700, 0));
      await tester.pumpAndSettle();
      expect(upvotes, 1);
    });
  });

  group('states', () {
    testWidgets('empty state explains the next step', (
      WidgetTester tester,
    ) async {
      await pumpComponent(
        tester,
        SizedBox(
          height: 320,
          child: CivicEmptyState(
            title: 'No open problems near you.',
            body: 'Pull down to check again.',
            actionLabel: 'Try again',
            onAction: () {},
          ),
        ),
      );

      expect(find.text('No open problems near you.'), findsOneWidget);
      expect(find.text('Try again'), findsOneWidget);
    });

    testWidgets('error state retries', (WidgetTester tester) async {
      int retries = 0;
      await pumpComponent(
        tester,
        CivicErrorState(
          message: 'Could not load your complaints.',
          retryLabel: 'Try again',
          onRetry: () => retries++,
        ),
      );

      await tester.tap(find.text('Try again'));
      await tester.pump();
      expect(retries, 1);
    });
  });

  testWidgets('gallery renders every section in Kannada, night theme', (
    WidgetTester tester,
  ) async {
    SharedPreferences.setMockInitialValues(<String, Object>{
      'locale_code': 'kn',
      'theme_mode': 'dark',
    });
    final SharedPreferences prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(
      ProviderScope(
        overrides: <Override>[
          sharedPreferencesProvider.overrideWithValue(prefs),
        ],
        child: MaterialApp(
          locale: const Locale('kn'),
          supportedLocales: AppLocalizations.supportedLocales,
          localizationsDelegates: <LocalizationsDelegate<dynamic>>[
            ...AppLocalizations.localizationsDelegates,
            GlobalMaterialLocalizations.delegate,
            GlobalCupertinoLocalizations.delegate,
          ],
          theme: buildCivicTheme(CivicColors.dark),
          home: const GalleryPage(),
        ),
      ),
    );
    await tester.pump();

    expect(find.text('ವಿನ್ಯಾಸ ಗ್ಯಾಲರಿ'), findsWidgets);
    expect(find.text('DVG-1041'), findsOneWidget);

    // Scrolling down reaches the state and instrument sections.
    await tester.scrollUntilVisible(
      find.text('ಲೋಡ್, ಖಾಲಿ, ದೋಷ'),
      400,
      scrollable: find.descendant(
        of: find.byKey(const Key('gallery_list')),
        matching: find.byType(Scrollable),
      ),
    );
    await tester.pump(const Duration(milliseconds: 200));
    expect(find.text('ಲೋಡ್, ಖಾಲಿ, ದೋಷ'), findsOneWidget);
  });
}
