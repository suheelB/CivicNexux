import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/core/reports/pending_report_store.dart';
import 'package:civic_nexus/core/reports/report_gateway.dart';
import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/core/reports/report_queue.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support/report_fakes.dart';

PendingReport _queued({String clientId = 'client-1'}) {
  return PendingReport(
    clientId: clientId,
    category: 'pothole',
    photoPaths: const <String>['/tmp/photo.jpg'],
    latitude: 14.4644,
    longitude: 75.9218,
    createdAt: DateTime(2026, 12, 7, 10),
  );
}

ProviderContainer _container({
  required InMemoryPendingReportStore store,
  required FakeReportGateway gateway,
}) {
  final ProviderContainer container = ProviderContainer(
    overrides: <Override>[
      pendingReportStoreProvider.overrideWithValue(store),
      reportGatewayProvider.overrideWithValue(gateway),
      photoStoreProvider.overrideWithValue(FakePhotoStore()),
    ],
  );
  addTearDown(container.dispose);
  return container;
}

void main() {
  test('a successful sync removes the queued report', () async {
    final InMemoryPendingReportStore store = InMemoryPendingReportStore();
    final FakeReportGateway gateway = FakeReportGateway();
    final ProviderContainer container = _container(store: store, gateway: gateway);

    final ReportQueue queue = container.read(reportQueueProvider.notifier);
    await queue.enqueue(_queued());
    expect(container.read(reportQueueProvider).count, 1);

    await queue.sync(force: true);

    expect(container.read(reportQueueProvider).count, 0);
    expect(await store.load(), isEmpty);
    expect(gateway.submits, 1);
  });

  test('a network failure keeps the report and schedules a backoff', () async {
    final InMemoryPendingReportStore store = InMemoryPendingReportStore();
    final FakeReportGateway gateway = FakeReportGateway(
      failure: const ApiException('network'),
    );
    final ProviderContainer container = _container(store: store, gateway: gateway);

    final ReportQueue queue = container.read(reportQueueProvider.notifier);
    await queue.enqueue(_queued());
    await queue.sync(force: true);

    final PendingReport row = (await store.load()).single;
    expect(row.attempts, 1);
    expect(row.lastError, 'network');
    expect(row.nextAttemptAt, isNotNull);
    expect(row.nextAttemptAt!.isAfter(DateTime.now()), isTrue);
    expect(container.read(reportQueueProvider).count, 1);
  });

  test('backoff doubles and is capped at an hour', () {
    expect(ReportQueue.backoffFor(1), const Duration(seconds: 60));
    expect(ReportQueue.backoffFor(2), const Duration(seconds: 120));
    expect(ReportQueue.backoffFor(3), const Duration(seconds: 240));
    expect(ReportQueue.backoffFor(7), const Duration(hours: 1));
  });

  test('a report the API refused is kept but not retried automatically', () async {
    final InMemoryPendingReportStore store = InMemoryPendingReportStore();
    final FakeReportGateway gateway = FakeReportGateway(
      failure: const ApiException('outside_service_area', statusCode: 422),
    );
    final ProviderContainer container = _container(store: store, gateway: gateway);

    final ReportQueue queue = container.read(reportQueueProvider.notifier);
    await queue.enqueue(_queued());
    await queue.sync(force: true);

    final PendingReport row = (await store.load()).single;
    expect(row.lastError, 'outside_service_area');
    expect(row.nextAttemptAt, isNull);
    expect(container.read(reportQueueProvider).lastError, 'outside_service_area');
  });

  test('the client geofence box accepts the city and rejects Bengaluru', () {
    expect(isInsideDavanagere(14.4644, 75.9218), isTrue);
    expect(isInsideDavanagere(12.9716, 77.5946), isFalse);
    expect(isInsideDavanagere(14.30, 75.9218), isFalse);
  });
}
