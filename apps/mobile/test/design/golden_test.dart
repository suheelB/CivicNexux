import 'dart:io';

import 'package:civic_nexus/design/components/civic_button.dart';
import 'package:civic_nexus/design/components/civic_category_tile.dart';
import 'package:civic_nexus/design/components/civic_complaint_card.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/components/civic_severity.dart';
import 'package:civic_nexus/design/components/civic_toggles.dart';
import 'package:civic_nexus/design/motion.dart';
import 'package:civic_nexus/design/theme.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:cupertino_ui/cupertino_ui.dart'
    show GlobalCupertinoLocalizations;
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// Loads the bundled fonts so goldens show real Latin, Kannada and mono glyphs
/// instead of test boxes.
Future<void> _loadFonts() async {
  const List<(String, String)> fonts = <(String, String)>[
    ('CivicSans', 'assets/fonts/NotoSans-Variable.ttf'),
    ('CivicSansKn', 'assets/fonts/NotoSansKannada-Variable.ttf'),
    ('CivicMono', 'assets/fonts/JetBrainsMono-Variable.ttf'),
  ];
  for (final (String family, String path) in fonts) {
    final Uint8List bytes = await File(path).readAsBytes();
    final FontLoader loader = FontLoader(family)
      ..addFont(Future<ByteData>.value(ByteData.view(bytes.buffer)));
    await loader.load();
  }
}

/// A fixed board of the components that encode the most design decisions:
/// category tile, severity meter, primary action, language toggle and a
/// complaint card.
Widget _board({
  required CivicColors colors,
  required Locale locale,
}) {
  const String pothole = 'Pothole';
  const String kannadaPothole = 'ಗುಂಡಿ';
  return MaterialApp(
    debugShowCheckedModeBanner: false,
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
        lite: true,
        child: ColoredBox(
          color: colors.bg,
          child: RepaintBoundary(
            key: const Key('board'),
            child: Padding(
              padding: const EdgeInsets.all(CivicSpace.l),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: <Widget>[
                  Row(
                    children: <Widget>[
                      const WardBadge(label: 'W27', highlighted: true),
                      const Spacer(),
                      CivicLanguageToggle(
                        kannadaSelected: locale.languageCode == 'kn',
                        onChanged: (bool _) {},
                      ),
                    ],
                  ),
                  const SizedBox(height: CivicSpace.m),
                  const CivicCategoryTile(
                    glyph: CivicGlyph.pothole,
                    label: pothole,
                    secondaryLabel: kannadaPothole,
                    selected: true,
                    onTap: _noop,
                  ),
                  const SizedBox(height: CivicSpace.m),
                  const CivicSeverityMeter(
                    severity: Severity.critical,
                    score: 94,
                    label: 'Critical',
                  ),
                  const SizedBox(height: CivicSpace.m),
                  const CivicComplaintCard(
                    complaintId: 'DVG-1041',
                    title: pothole,
                    statusLabel: 'Sent to a department',
                    wardLabel: 'W01',
                    slaLabel: 'Due in 6 h',
                    slaProgress: 0.42,
                  ),
                  const SizedBox(height: CivicSpace.m),
                  CivicButton(
                    label: 'Report a problem',
                    icon: CivicGlyph.camera,
                    onPressed: _noop,
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    ),
  );
}

void _noop() {}

void main() {
  setUpAll(_loadFonts);

  for (final (String name, CivicColors colors) in <(String, CivicColors)>[
    ('dark', CivicColors.dark),
    ('light', CivicColors.light),
  ]) {
    for (final (String code, Locale locale) in <(String, Locale)>[
      ('en', const Locale('en')),
      ('kn', const Locale('kn')),
    ]) {
      testWidgets('component board $name $code matches its golden', (
        WidgetTester tester,
      ) async {
        tester.view.devicePixelRatio = 1;
        tester.view.physicalSize = const Size(400, 720);
        addTearDown(tester.view.reset);

        await tester.pumpWidget(_board(colors: colors, locale: locale));
        await tester.pump(const Duration(milliseconds: 100));

        await expectLater(
          find.byKey(const Key('board')),
          matchesGoldenFile('goldens/components_${name}_$code.png'),
        );
      });
    }
  }
}
