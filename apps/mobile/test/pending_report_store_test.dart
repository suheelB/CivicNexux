import 'package:civic_nexus/core/reports/pending_report_store.dart';
import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';

/// Runs the queue against a real SQLite database (drift + native), not a fake.
///
/// `sqlite3` 3.x supplies the native library through its build hook, so no
/// library path is hard-coded for any platform.

PendingReport _report({
  String clientId = 'client-1',
  DateTime? createdAt,
  String category = 'pothole',
  List<String>? photos,
}) {
  return PendingReport(
    clientId: clientId,
    category: category,
    photoPaths: photos ?? const <String>['/data/a.jpg', '/data/b.jpg'],
    latitude: 14.4644,
    longitude: 75.9218,
    accuracyM: 12.5,
    note: 'in front of the school gate',
    createdAt: createdAt ?? DateTime(2026, 12, 7, 9),
  );
}

void main() {
  late PendingReportDatabase database;
  late DriftPendingReportStore store;

  setUp(() {
    database = PendingReportDatabase.forTesting(NativeDatabase.memory());
    store = DriftPendingReportStore(database);
  });

  tearDown(() async {
    await database.close();
  });

  test('round-trips a report through SQLite', () async {
    await store.save(_report());

    final PendingReport row = (await store.load()).single;
    expect(row.clientId, 'client-1');
    expect(row.category, 'pothole');
    expect(row.photoPaths, <String>['/data/a.jpg', '/data/b.jpg']);
    expect(row.latitude, closeTo(14.4644, 1e-9));
    expect(row.longitude, closeTo(75.9218, 1e-9));
    expect(row.accuracyM, 12.5);
    expect(row.note, 'in front of the school gate');
    expect(row.createdAt, DateTime(2026, 12, 7, 9));
    expect(row.attempts, 0);
    expect(row.nextAttemptAt, isNull);
    expect(row.lastError, isNull);
  });

  test('a second save updates the same row (idempotent client_id)', () async {
    await store.save(_report());
    final DateTime retryAt = DateTime(2026, 12, 7, 9, 1);
    await store.save(
      _report().withAttempt(attempts: 1, nextAttemptAt: retryAt, error: 'network'),
    );

    final List<PendingReport> rows = await store.load();
    expect(rows, hasLength(1));
    expect(rows.single.attempts, 1);
    expect(rows.single.nextAttemptAt, retryAt);
    expect(rows.single.lastError, 'network');
  });

  test('reports come back oldest first', () async {
    await store.save(_report(clientId: 'later', createdAt: DateTime(2026, 12, 7, 12)));
    await store.save(_report(clientId: 'earlier', createdAt: DateTime(2026, 12, 7, 8)));

    final List<String> order = (await store.load())
        .map((PendingReport report) => report.clientId)
        .toList();
    expect(order, <String>['earlier', 'later']);
  });

  test('delete removes only the requested report', () async {
    await store.save(_report(clientId: 'keep'));
    await store.save(_report(clientId: 'drop'));

    await store.delete('drop');

    final List<String> left = (await store.load())
        .map((PendingReport report) => report.clientId)
        .toList();
    expect(left, <String>['keep']);
  });

  test('nullable fields survive a round trip', () async {
    final PendingReport bare = PendingReport(
      clientId: 'bare',
      category: 'other',
      photoPaths: const <String>['/data/only.jpg'],
      latitude: 14.5,
      longitude: 75.9,
      createdAt: DateTime(2026, 12, 7, 9),
    );
    await store.save(bare);

    final PendingReport row = (await store.load()).single;
    expect(row.accuracyM, isNull);
    expect(row.note, isNull);
    expect(row.attempts, 0);
    expect(row.toDraft().note, isNull);
    expect(row.toDraft().photoPaths, <String>['/data/only.jpg']);
  });
}
