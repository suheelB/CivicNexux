import 'package:civic_nexus/core/location/location_service.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/core/reports/camera_service.dart';
import 'package:civic_nexus/core/reports/photo_store.dart';
import 'package:civic_nexus/core/reports/report_gateway.dart';
import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/core/reports/speech_service.dart';

/// A point inside the Davanagere box, for tests.
const DeviceLocation insideDavanagere = DeviceLocation(
  latitude: 14.4644,
  longitude: 75.9218,
  accuracyM: 12,
);

/// A point outside the city (Bengaluru).
const DeviceLocation outsideDavanagerePoint = DeviceLocation(
  latitude: 12.9716,
  longitude: 77.5946,
  accuracyM: 15,
);

/// Returns a fixed position, or throws the configured failure.
class FakeLocationService implements LocationService {
  FakeLocationService({this.location = insideDavanagere, this.failure});

  final DeviceLocation location;
  final LocationFailureKind? failure;

  @override
  Future<DeviceLocation> current() async {
    final LocationFailureKind? kind = failure;
    if (kind != null) {
      throw LocationFailure(kind);
    }
    return location;
  }
}

/// Returns a fixed photo path instead of opening a camera.
class FakeCameraService implements CameraService {
  FakeCameraService({this.path, this.failure = false});

  final String? path;
  final bool failure;

  @override
  Future<String?> takePhoto() async {
    if (failure) {
      throw const CameraFailure();
    }
    return path;
  }
}

/// Keeps photo paths as given; the app's real store copies files.
class FakePhotoStore implements PhotoStore {
  final List<String> deleted = <String>[];

  @override
  Future<String> persist(String sourcePath, String clientId, int index) async {
    return sourcePath;
  }

  @override
  Future<void> deleteAll(String clientId) async {
    deleted.add(clientId);
  }
}

/// A submitter whose behaviour the test switches between online and offline.
class FakeReportGateway implements ReportGateway {
  FakeReportGateway({this.failure, this.suggestion});

  /// Thrown by [submit] when set.
  ApiException? failure;

  /// Verdict returned by [aiSuggestion].
  AiSuggestion? suggestion;

  /// How many submit calls were made.
  int submits = 0;

  @override
  Future<SubmitOutcome> submit(ReportDraft draft) async {
    submits += 1;
    final ApiException? error = failure;
    if (error != null) {
      throw error;
    }
    return const SubmitOutcome(complaintId: 42);
  }

  @override
  Future<AiSuggestion?> aiSuggestion(int complaintId) async => suggestion;
}

/// No dictation on the test device.
class FakeSpeechService implements SpeechService {
  @override
  Future<String?> listenOnce({required String localeId}) async => null;
}
