import 'dart:convert';
import 'dart:io';

import 'package:drift/drift.dart';
import 'package:drift_flutter/drift_flutter.dart';

import 'package:civic_nexus/core/reports/report_models.dart';

part 'pending_report_store.g.dart';

/// One queued report, kept until the API accepts it.
class PendingReport {
  const PendingReport({
    required this.clientId,
    required this.category,
    required this.photoPaths,
    required this.latitude,
    required this.longitude,
    required this.createdAt,
    this.accuracyM,
    this.note,
    this.attempts = 0,
    this.nextAttemptAt,
    this.lastError,
  });

  /// Idempotency key; also the primary key of the queue table.
  final String clientId;

  /// API category value.
  final String category;

  /// Stored photo files.
  final List<String> photoPaths;

  /// WGS84 latitude.
  final double latitude;

  /// WGS84 longitude.
  final double longitude;

  /// GPS accuracy in metres.
  final double? accuracyM;

  /// Optional note.
  final String? note;

  /// When the citizen filed it.
  final DateTime createdAt;

  /// Failed attempts so far.
  final int attempts;

  /// Earliest time to try again (exponential backoff).
  final DateTime? nextAttemptAt;

  /// Last failure, for the settings/queue display.
  final String? lastError;

  /// Build a queued entry from an in-progress draft.
  factory PendingReport.fromDraft(ReportDraft draft) {
    return PendingReport(
      clientId: draft.clientId,
      category: draft.category.apiValue,
      photoPaths: draft.photoPaths,
      latitude: draft.latitude,
      longitude: draft.longitude,
      accuracyM: draft.accuracyM,
      note: draft.note,
      createdAt: DateTime.now(),
    );
  }

  /// The draft to hand to the submitter.
  ReportDraft toDraft() {
    return ReportDraft(
      clientId: clientId,
      category: ReportCategoryApi.fromApiValue(category) ?? ReportCategory.other,
      photoPaths: photoPaths,
      latitude: latitude,
      longitude: longitude,
      accuracyM: accuracyM,
      note: note,
    );
  }

  /// Copy with new attempt bookkeeping.
  PendingReport withAttempt({required int attempts, DateTime? nextAttemptAt, String? error}) {
    return PendingReport(
      clientId: clientId,
      category: category,
      photoPaths: photoPaths,
      latitude: latitude,
      longitude: longitude,
      accuracyM: accuracyM,
      note: note,
      createdAt: createdAt,
      attempts: attempts,
      nextAttemptAt: nextAttemptAt,
      lastError: error ?? lastError,
    );
  }
}

/// Persistence for the offline queue.
abstract class PendingReportStore {
  /// All queued reports, oldest first.
  Future<List<PendingReport>> load();

  /// Insert or update one report.
  Future<void> save(PendingReport report);

  /// Drop a report once the API accepted it.
  Future<void> delete(String clientId);
}

/// In-memory store, used by widget tests.
class InMemoryPendingReportStore implements PendingReportStore {
  final Map<String, PendingReport> _rows = <String, PendingReport>{};

  @override
  Future<List<PendingReport>> load() async {
    final List<PendingReport> rows = _rows.values.toList()
      ..sort((PendingReport a, PendingReport b) => a.createdAt.compareTo(b.createdAt));
    return rows;
  }

  @override
  Future<void> save(PendingReport report) async {
    _rows[report.clientId] = report;
  }

  @override
  Future<void> delete(String clientId) async {
    _rows.remove(clientId);
  }
}

/// Queue table. The class name avoids clashing with the [PendingReport] model.
class QueuedReports extends Table {
  /// Idempotency key.
  TextColumn get clientId => text()();

  /// API category value.
  TextColumn get category => text()();

  /// JSON array of photo paths.
  TextColumn get photos => text()();

  /// WGS84 latitude.
  RealColumn get latitude => real()();

  /// WGS84 longitude.
  RealColumn get longitude => real()();

  /// GPS accuracy, metres.
  RealColumn get accuracyM => real().nullable()();

  /// Optional note.
  TextColumn get note => text().nullable()();

  /// When the citizen filed it.
  DateTimeColumn get createdAt => dateTime()();

  /// Failed attempts so far.
  IntColumn get attempts => integer().withDefault(const Constant(0))();

  /// Earliest time to retry.
  DateTimeColumn get nextAttemptAt => dateTime().nullable()();

  /// Last failure code.
  TextColumn get lastError => text().nullable()();

  @override
  Set<Column<Object>> get primaryKey => <Column<Object>>{clientId};
}

/// Drift database holding the offline queue.
@DriftDatabase(tables: <Type>[QueuedReports])
class PendingReportDatabase extends _$PendingReportDatabase {
  /// Open the on-device database.
  PendingReportDatabase()
    : super(
        driftDatabase(
          name: 'civic_nexus_queue',
          native: const DriftNativeOptions(shareAcrossIsolates: true),
        ),
      );

  /// Use an injected executor (tests, in-memory databases).
  PendingReportDatabase.forTesting(super.executor);

  @override
  int get schemaVersion => 1;

  @override
  MigrationStrategy get migration => MigrationStrategy(
    onCreate: (Migrator m) async {
      await m.createAll();
    },
  );
}

/// Drift-backed queue: reports survive the app being killed.
class DriftPendingReportStore implements PendingReportStore {
  DriftPendingReportStore(this._db);

  final PendingReportDatabase _db;

  @override
  Future<List<PendingReport>> load() async {
    final List<QueuedReport> rows = await (_db.select(
      _db.queuedReports,
    )..orderBy(<OrderClauseGenerator<$QueuedReportsTable>>[
        (QueuedReports t) => OrderingTerm(expression: t.createdAt),
      ])).get();
    return rows.map(_fromRow).toList();
  }

  @override
  Future<void> save(PendingReport report) async {
    await _db
        .into(_db.queuedReports)
        .insertOnConflictUpdate(
          QueuedReportsCompanion.insert(
            clientId: report.clientId,
            category: report.category,
            photos: jsonEncode(report.photoPaths),
            latitude: report.latitude,
            longitude: report.longitude,
            accuracyM: Value<double?>(report.accuracyM),
            note: Value<String?>(report.note),
            createdAt: report.createdAt,
            attempts: Value<int>(report.attempts),
            nextAttemptAt: Value<DateTime?>(report.nextAttemptAt),
            lastError: Value<String?>(report.lastError),
          ),
        );
  }

  @override
  Future<void> delete(String clientId) async {
    await (_db.delete(
      _db.queuedReports,
    )..where((QueuedReports t) => t.clientId.equals(clientId))).go();
  }

  PendingReport _fromRow(QueuedReport row) {
    return PendingReport(
      clientId: row.clientId,
      category: row.category,
      photoPaths: (jsonDecode(row.photos) as List<dynamic>).cast<String>(),
      latitude: row.latitude,
      longitude: row.longitude,
      accuracyM: row.accuracyM,
      note: row.note,
      createdAt: row.createdAt,
      attempts: row.attempts,
      nextAttemptAt: row.nextAttemptAt,
      lastError: row.lastError,
    );
  }
}

/// Absolute paths that exist on disk; prunes ones the OS removed.
Future<List<String>> existingPaths(List<String> paths) async {
  final List<String> kept = <String>[];
  for (final String path in paths) {
    if (await File(path).exists()) {
      kept.add(path);
    }
  }
  return kept;
}
