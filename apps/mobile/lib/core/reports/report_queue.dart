import 'dart:async';
import 'dart:math' as math;

import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/core/reports/pending_report_store.dart';
import 'package:civic_nexus/core/reports/photo_store.dart';
import 'package:civic_nexus/core/reports/report_gateway.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Queue plus sync state for the home banner.
class QueueState {
  const QueueState({
    this.pending = const <PendingReport>[],
    this.syncing = false,
    this.lastError,
  });

  /// Reports waiting to be sent, oldest first.
  final List<PendingReport> pending;

  /// Whether a sync pass is running.
  final bool syncing;

  /// API code of a report the server refused and cannot be retried automatically.
  final String? lastError;

  /// How many reports are waiting.
  int get count => pending.length;
}

/// Sends queued reports and retries failures with exponential backoff.
///
/// Backoff: 60 s, 120 s, 240 s ... capped at an hour. A report the API refuses
/// for a non-transient reason (outside the city, validation) stays queued but is
/// not retried automatically.
class ReportQueue extends Notifier<QueueState> {
  Timer? _timer;

  /// Codes that a retry cannot fix.
  static const Set<String> _fatalCodes = <String>{
    'outside_service_area',
    'validation',
    'unauthorized',
    'forbidden',
  };

  @override
  QueueState build() {
    ref.onDispose(() => _timer?.cancel());
    return const QueueState();
  }

  PendingReportStore get _store => ref.read(pendingReportStoreProvider);

  /// Read the queue from storage; call once the app is up.
  Future<void> load() async {
    state = QueueState(pending: await _store.load(), syncing: state.syncing);
    _schedule();
  }

  /// Persist a report that could not be sent now.
  Future<void> enqueue(PendingReport report) async {
    await _store.save(report);
    await load();
  }

  /// Try to send everything that is due.
  ///
  /// Args:
  ///   force: Ignore the backoff window (manual "send now").
  Future<void> sync({bool force = false}) async {
    if (state.syncing) {
      return;
    }
    final DateTime now = DateTime.now();
    final List<PendingReport> pending = await _store.load();
    final List<PendingReport> due = pending
        .where(
          (PendingReport report) =>
              force ||
              report.nextAttemptAt == null ||
              !report.nextAttemptAt!.isAfter(now),
        )
        .toList();
    if (due.isEmpty) {
      state = QueueState(pending: pending, lastError: state.lastError);
      _schedule();
      return;
    }

    state = QueueState(pending: pending, syncing: true);
    String? fatal;

    for (final PendingReport report in due) {
      try {
        await ref.read(reportGatewayProvider).submit(report.toDraft());
        await _store.delete(report.clientId);
        await ref.read(photoStoreProvider).deleteAll(report.clientId);
      } on ApiException catch (error) {
        if (_fatalCodes.contains(error.code)) {
          // Keep it visible; the citizen must fix something (place, session).
          await _store.save(
            report.withAttempt(
              attempts: report.attempts + 1,
              nextAttemptAt: null,
              error: error.code,
            ),
          );
          fatal = error.code;
          continue;
        }
        final int attempts = report.attempts + 1;
        await _store.save(
          report.withAttempt(
            attempts: attempts,
            nextAttemptAt: now.add(backoffFor(attempts)),
            error: error.code,
          ),
        );
      }
    }

    state = QueueState(pending: await _store.load(), lastError: fatal);
    _schedule();
  }

  /// Wait before the next automatic attempt: 60 s, 120 s ... capped at an hour.
  static Duration backoffFor(int attempts) {
    final int exponent = math.min(math.max(attempts, 1) - 1, 6);
    return Duration(seconds: math.min(60 * (1 << exponent), 3600));
  }

  void _schedule() {
    _timer?.cancel();
    final DateTime now = DateTime.now();
    DateTime? earliest;
    for (final PendingReport report in state.pending) {
      final DateTime? due = report.nextAttemptAt;
      if (due != null && due.isAfter(now)) {
        if (earliest == null || due.isBefore(earliest)) {
          earliest = due;
        }
      }
    }
    if (earliest == null) {
      return;
    }
    _timer = Timer(earliest.difference(now), () => sync());
  }
}

/// Offline queue state.
final NotifierProvider<ReportQueue, QueueState> reportQueueProvider =
    NotifierProvider<ReportQueue, QueueState>(ReportQueue.new);

/// Where queued reports are stored. Overridden with the in-memory store in tests.
final Provider<PendingReportStore> pendingReportStoreProvider =
    Provider<PendingReportStore>((Ref ref) {
      final PendingReportDatabase database = PendingReportDatabase();
      ref.onDispose(database.close);
      return DriftPendingReportStore(database);
    });

/// Where captured photos are kept.
final Provider<PhotoStore> photoStoreProvider = Provider<PhotoStore>(
  (Ref ref) => AppSupportPhotoStore(),
);
