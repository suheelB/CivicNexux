import 'package:civic_nexus/core/community/community_api.dart';
import 'package:civic_nexus/core/community/community_models.dart';
import 'package:civic_nexus/core/community/deep_link.dart';
import 'package:civic_nexus/core/location/location_service.dart';
import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'support/pump_app.dart';

final DateTime when = DateTime(2026, 12, 8, 9, 30);

ComplaintTimeline timelineFor({
  int id = 7,
  ComplaintState status = ComplaintState.forwarded,
  int affected = 2,
}) {
  return ComplaintTimeline(
    complaintId: id,
    category: ReportCategory.pothole,
    status: status,
    affectedCount: affected,
    createdAt: when,
    items: <TimelineEntry>[
      TimelineEntry(eventType: 'created', createdAt: when),
      TimelineEntry(
        eventType: 'status_changed',
        createdAt: when.add(const Duration(hours: 2)),
        fromStatus: ComplaintState.submitted,
        toStatus: ComplaintState.forwarded,
        note: 'Sent to roads',
      ),
    ],
  );
}

class FakeCommunityApi implements CommunityApi {
  FakeCommunityApi({
    this.summaries = const <ComplaintSummary>[],
    ComplaintTimeline? timeline,
    this.nearbyIssues = const <NearbyIssue>[],
    this.wardStats = const <WardStat>[],
    this.updates = const <AppNotification>[],
  }) : _timeline = timeline;

  final List<ComplaintSummary> summaries;
  ComplaintTimeline? _timeline;
  final List<NearbyIssue> nearbyIssues;
  final List<WardStat> wardStats;
  final List<AppNotification> updates;

  final List<int> upvoted = <int>[];
  String? reopenedWith;
  int reopenedId = 0;

  @override
  Future<List<ComplaintSummary>> myComplaints() async => summaries;

  @override
  Future<ComplaintTimeline> timeline(int complaintId) async =>
      _timeline ?? timelineFor(id: complaintId);

  @override
  Future<UpvoteResult> upvote(int complaintId) async {
    upvoted.add(complaintId);
    return const UpvoteResult(affectedCount: 3, counted: true);
  }

  @override
  Future<void> reopen(int complaintId, String reason) async {
    reopenedId = complaintId;
    reopenedWith = reason;
    _timeline = ComplaintTimeline(
      complaintId: complaintId,
      category: ReportCategory.pothole,
      status: ComplaintState.reopened,
      affectedCount: 2,
      createdAt: when,
      items: <TimelineEntry>[
        ...timelineFor(id: complaintId).items,
        TimelineEntry(
          eventType: 'status_changed',
          createdAt: when.add(const Duration(days: 1)),
          fromStatus: ComplaintState.resolved,
          toStatus: ComplaintState.reopened,
          note: reason,
        ),
      ],
    );
  }

  @override
  Future<List<NearbyIssue>> nearby({
    required double latitude,
    required double longitude,
    int radiusM = 1000,
  }) async => nearbyIssues;

  @override
  Future<List<WardStat>> wards() async => wardStats;

  @override
  Future<List<AppNotification>> notifications() async => updates;
}

class StubLocationService implements LocationService {
  @override
  Future<DeviceLocation> current() async {
    return const DeviceLocation(latitude: 14.46, longitude: 75.92, accuracyM: 10);
  }
}

void main() {
  test('complaint deep links parse every form a notification carries', () {
    expect(complaintIdFromLink('civicnexus://complaint/42'), 42);
    expect(complaintIdFromLink('https://civicnexus.in/complaint/42'), 42);
    expect(complaintIdFromLink('/complaints/42'), 42);
    expect(complaintIdFromLink('civicnexus://wards'), isNull);
    expect(complaintIdFromLink('nonsense'), isNull);
    expect(complaintIdFromPayload(<String, String?>{'complaint_id': '9'}), 9);
    expect(
      complaintIdFromPayload(<String, String?>{'link': 'civicnexus://complaint/3'}),
      3,
    );
    expect(complaintIdFromPayload(<String, String?>{}), isNull);
    expect(complaintPath(9), '/complaints/9');
  });

  testWidgets('my complaints lists the citizen rows and opens the timeline', (
    WidgetTester tester,
  ) async {
    final FakeCommunityApi api = FakeCommunityApi(
      summaries: <ComplaintSummary>[
        ComplaintSummary(
          id: 7,
          category: ReportCategory.pothole,
          status: ComplaintState.forwarded,
          affectedCount: 2,
          createdAt: when,
        ),
      ],
      timeline: timelineFor(),
    );

    await pumpApp(
      tester,
      prefs: signedInPrefs(),
      overrides: <Override>[communityApiProvider.overrideWithValue(api)],
    );

    await tester.tap(find.byKey(const Key('home_my_complaints')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('complaint_7')), findsOneWidget);
    expect(find.textContaining('Pothole'), findsWidgets);

    await tester.tap(find.byKey(const Key('complaint_7')));
    await tester.pumpAndSettle();

    // The timeline is drawn in the order the API returned it, with the officer note.
    expect(find.byKey(const Key('timeline_entry_0')), findsOneWidget);
    expect(find.byKey(const Key('timeline_entry_1')), findsOneWidget);
    expect(find.text('Sent to roads'), findsOneWidget);
    expect(
      tester.getTopLeft(find.byKey(const Key('timeline_entry_0'))).dy,
      lessThan(tester.getTopLeft(find.byKey(const Key('timeline_entry_1'))).dy),
    );
    expect(find.byKey(const Key('detail_status')), findsOneWidget);
  });

  testWidgets('a resolved complaint can be reopened with a reason', (
    WidgetTester tester,
  ) async {
    final FakeCommunityApi api = FakeCommunityApi(
      summaries: <ComplaintSummary>[
        ComplaintSummary(
          id: 7,
          category: ReportCategory.pothole,
          status: ComplaintState.resolved,
          affectedCount: 4,
          createdAt: when,
        ),
      ],
      timeline: timelineFor(status: ComplaintState.resolved),
    );

    await pumpApp(
      tester,
      prefs: signedInPrefs(),
      overrides: <Override>[communityApiProvider.overrideWithValue(api)],
    );
    await tester.tap(find.byKey(const Key('home_my_complaints')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('complaint_7')));
    await tester.pumpAndSettle();

    await tester.scrollUntilVisible(find.byKey(const Key('reopen_button')), 200);
    await tester.tap(find.byKey(const Key('reopen_button')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const Key('reopen_reason')),
      'The pit is back after the rain',
    );
    await tester.tap(find.byKey(const Key('reopen_submit')));
    await tester.pumpAndSettle();

    expect(api.reopenedId, 7);
    expect(api.reopenedWith, 'The pit is back after the rain');
    expect(find.byKey(const Key('reopen_button')), findsNothing);
  });

  testWidgets('nearby issues show a map and count a me-too upvote', (
    WidgetTester tester,
  ) async {
    final FakeCommunityApi api = FakeCommunityApi(
      nearbyIssues: <NearbyIssue>[
        NearbyIssue(
          id: 12,
          category: ReportCategory.garbage,
          status: ComplaintState.forwarded,
          latitude: 14.4601,
          longitude: 75.9203,
          affectedCount: 2,
          createdAt: when,
        ),
      ],
    );

    await pumpApp(
      tester,
      prefs: signedInPrefs(),
      overrides: <Override>[
        communityApiProvider.overrideWithValue(api),
        locationServiceProvider.overrideWithValue(StubLocationService()),
      ],
    );

    await tester.tap(find.byKey(const Key('home_nearby')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('nearby_map_placeholder')), findsOneWidget);
    expect(find.byKey(const Key('nearby_12')), findsOneWidget);

    await tester.tap(find.byKey(const Key('nearby_upvote_12')));
    await tester.pumpAndSettle();

    expect(api.upvoted, <int>[12]);
  });

  testWidgets('the ward report card shows open, resolved and average time', (
    WidgetTester tester,
  ) async {
    final FakeCommunityApi api = FakeCommunityApi(
      wardStats: const <WardStat>[
        WardStat(
          code: 'W01',
          wardNumber: 1,
          nameEn: 'Gandhi Nagar',
          nameKn: 'ಗಾಂಧಿ ನಗರ',
          openCount: 3,
          resolvedCount: 5,
          avgResolutionHours: 12.5,
        ),
        WardStat(
          code: 'W02',
          wardNumber: 2,
          nameEn: 'Vinobha Nagar',
          nameKn: 'ವಿನೋಬಾ ನಗರ',
          openCount: 0,
          resolvedCount: 0,
        ),
      ],
    );

    await pumpApp(
      tester,
      prefs: signedInPrefs(),
      overrides: <Override>[communityApiProvider.overrideWithValue(api)],
    );

    await tester.tap(find.byKey(const Key('home_wards')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('ward_W01')), findsOneWidget);
    expect(find.textContaining('3 open'), findsOneWidget);
    expect(find.textContaining('5 resolved'), findsOneWidget);
    expect(find.textContaining('12.5'), findsOneWidget);
    expect(find.textContaining('No fixes yet'), findsOneWidget);
  });

  testWidgets('a notification opens the complaint it is about', (
    WidgetTester tester,
  ) async {
    final FakeCommunityApi api = FakeCommunityApi(
      timeline: timelineFor(id: 9),
      updates: <AppNotification>[
        AppNotification(
          id: 1,
          complaintId: 9,
          title: 'Work started',
          body: 'Your complaint is being worked on.',
          createdAt: when,
        ),
      ],
    );

    await pumpApp(
      tester,
      prefs: signedInPrefs(),
      overrides: <Override>[communityApiProvider.overrideWithValue(api)],
    );

    await tester.tap(find.byKey(const Key('home_updates')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('update_1')), findsOneWidget);

    await tester.tap(find.byKey(const Key('update_1')));
    await tester.pumpAndSettle();

    expect(find.text('Complaint #9'), findsOneWidget);
    expect(find.byKey(const Key('timeline_entry_0')), findsOneWidget);
  });

  testWidgets('the tracking screens are in Kannada when Kannada is chosen', (
    WidgetTester tester,
  ) async {
    final FakeCommunityApi api = FakeCommunityApi(
      wardStats: const <WardStat>[
        WardStat(
          code: 'W01',
          wardNumber: 1,
          nameEn: 'Gandhi Nagar',
          nameKn: 'ಗಾಂಧಿ ನಗರ',
          openCount: 1,
          resolvedCount: 0,
        ),
      ],
    );

    await pumpApp(
      tester,
      prefs: signedInPrefs(locale: 'kn'),
      overrides: <Override>[communityApiProvider.overrideWithValue(api)],
    );

    await tester.tap(find.byKey(const Key('home_wards')));
    await tester.pumpAndSettle();

    expect(find.text('ವಾರ್ಡ್ ವರದಿ'), findsWidgets);
    expect(find.textContaining('ಗಾಂಧಿ ನಗರ'), findsOneWidget);
  });
}
