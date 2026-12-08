import 'dart:convert';
import 'dart:io';

import 'package:civic_nexus/core/location/location_service.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/core/reports/camera_service.dart';
import 'package:civic_nexus/core/reports/pending_report_store.dart';
import 'package:civic_nexus/core/reports/report_gateway.dart';
import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/core/reports/report_queue.dart';
import 'package:civic_nexus/core/reports/speech_service.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'support/pump_app.dart';
import 'support/report_fakes.dart';

/// 1x1 transparent PNG, so `Image.file` has something real to decode.
const String _tinyPng =
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==';

void main() {
  late Directory tempDir;
  late String photoPath;

  setUp(() async {
    tempDir = await Directory.systemTemp.createTemp('civic_report_test');
    final File photo = File('${tempDir.path}/photo.png');
    await photo.writeAsBytes(base64Decode(_tinyPng));
    photoPath = photo.path;
  });

  tearDown(() async {
    if (await tempDir.exists()) {
      await tempDir.delete(recursive: true);
    }
  });

  // The confirm step is a long ListView; later widgets are only built once they
  // are scrolled into view.
  Future<void> scrollTo(WidgetTester tester, Key key) async {
    await tester.scrollUntilVisible(
      find.byKey(key),
      250,
      scrollable: find.byType(Scrollable).last,
    );
    await tester.pumpAndSettle();
  }

  List<Override> overridesFor({
    required FakeReportGateway gateway,
    DeviceLocation location = insideDavanagere,
    bool cameraFails = false,
  }) {
    return <Override>[
      locationServiceProvider.overrideWithValue(
        FakeLocationService(location: location),
      ),
      cameraServiceProvider.overrideWithValue(
        FakeCameraService(path: photoPath, failure: cameraFails),
      ),
      photoStoreProvider.overrideWithValue(FakePhotoStore()),
      speechServiceProvider.overrideWithValue(FakeSpeechService()),
      reportGatewayProvider.overrideWithValue(gateway),
    ];
  }

  testWidgets('three taps from home reach the confirm screen', (
    WidgetTester tester,
  ) async {
    await pumpApp(
      tester,
      prefs: signedInPrefs(),
      overrides: overridesFor(gateway: FakeReportGateway()),
    );

    await tester.tap(find.byKey(const Key('report_problem')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('report_category_pothole')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('capture_photo')));
    await tester.pumpAndSettle();
    await scrollTo(tester, const Key('submit_report'));

    expect(find.byKey(const Key('submit_report')), findsOneWidget);
    expect(find.byKey(const Key('map_placeholder')), findsOneWidget);
    expect(find.byKey(const Key('accuracy_label')), findsOneWidget);
  });

  testWidgets('a point outside Davanagere blocks submission', (
    WidgetTester tester,
  ) async {
    await pumpApp(
      tester,
      prefs: signedInPrefs(),
      overrides: overridesFor(
        gateway: FakeReportGateway(),
        location: outsideDavanagerePoint,
      ),
    );

    await tester.tap(find.byKey(const Key('report_problem')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('report_category_garbage')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('capture_photo')));
    await tester.pumpAndSettle();

    await scrollTo(tester, const Key('outside_city'));
    expect(find.byKey(const Key('outside_city')), findsOneWidget);
    final FilledButton submit = tester.widget<FilledButton>(
      find.byKey(const Key('submit_report')),
    );
    expect(submit.onPressed, isNull);
  });

  testWidgets('offline submit is queued, then sent when back online', (
    WidgetTester tester,
  ) async {
    final FakeReportGateway gateway = FakeReportGateway(
      failure: const ApiException('network'),
    );
    final ProviderContainer container = await pumpApp(
      tester,
      prefs: signedInPrefs(),
      overrides: overridesFor(gateway: gateway),
    );

    await tester.tap(find.byKey(const Key('report_problem')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('report_category_drainage')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('capture_photo')));
    await tester.pumpAndSettle();
    await scrollTo(tester, const Key('submit_report'));
    await tester.tap(find.byKey(const Key('submit_report')));
    await tester.pumpAndSettle();

    // Queued instead of failing.
    expect(find.text('Saved on this phone'), findsWidgets);
    expect(container.read(reportQueueProvider).count, 1);
    final List<PendingReport> rows = await container
        .read(pendingReportStoreProvider)
        .load();
    expect(rows.single.clientId, isNotEmpty);
    expect(rows.single.category, 'drainage');

    // Home shows the waiting banner.
    await tester.tap(find.byKey(const Key('done_button')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('queue_banner')), findsOneWidget);
    expect(find.text('1 report(s) waiting to send'), findsOneWidget);

    // Back online: the manual retry sends it and clears the queue.
    gateway.failure = null;
    await tester.tap(find.byKey(const Key('queue_retry')));
    await tester.pumpAndSettle();

    expect(container.read(reportQueueProvider).count, 0);
    expect(find.byKey(const Key('queue_banner')), findsNothing);
    expect(gateway.submits, 2);
  });

  testWidgets('the server geofence refusal is shown in the UI', (
    WidgetTester tester,
  ) async {
    final FakeReportGateway gateway = FakeReportGateway(
      failure: const ApiException('outside_service_area', statusCode: 422),
    );
    await pumpApp(
      tester,
      prefs: signedInPrefs(),
      overrides: overridesFor(gateway: gateway),
    );

    await tester.tap(find.byKey(const Key('report_problem')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('report_category_pothole')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('capture_photo')));
    await tester.pumpAndSettle();
    await scrollTo(tester, const Key('submit_report'));
    await tester.tap(find.byKey(const Key('submit_report')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('report_error')), findsOneWidget);
    expect(
      find.text(
        'This place is outside Davanagere City Corporation limits, so the report cannot be accepted.',
      ),
      findsOneWidget,
    );
    expect(find.byKey(const Key('submit_report')), findsOneWidget);
  });

  testWidgets('the AI suggestion appears as soon as the API returns it', (
    WidgetTester tester,
  ) async {
    final FakeReportGateway gateway = FakeReportGateway(
      suggestion: const AiSuggestion(
        category: 'garbage',
        severity: 'high',
        score: 78,
      ),
    );
    await pumpApp(
      tester,
      prefs: signedInPrefs(),
      overrides: overridesFor(gateway: gateway),
    );

    await tester.tap(find.byKey(const Key('report_problem')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('report_category_garbage')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('capture_photo')));
    await tester.pumpAndSettle();
    await scrollTo(tester, const Key('submit_report'));
    await tester.tap(find.byKey(const Key('submit_report')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('ai_suggestion')), findsOneWidget);
    expect(find.text('AI suggests: Garbage, severity High'), findsOneWidget);
  });

  testWidgets('denied camera permission shows a friendly message', (
    WidgetTester tester,
  ) async {
    await pumpApp(
      tester,
      prefs: signedInPrefs(),
      overrides: overridesFor(
        gateway: FakeReportGateway(),
        cameraFails: true,
      ),
    );

    await tester.tap(find.byKey(const Key('report_problem')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('report_category_pothole')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('capture_photo')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('camera_denied')), findsOneWidget);
  });
}
