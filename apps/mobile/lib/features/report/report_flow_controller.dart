import 'dart:async';

import 'package:civic_nexus/core/location/location_service.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/core/reports/camera_service.dart';
import 'package:civic_nexus/core/reports/pending_report_store.dart';
import 'package:civic_nexus/core/reports/report_gateway.dart';
import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/core/reports/report_queue.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Which step of the flow is on screen.
enum ReportStep { category, capture, confirm, sent }

/// Everything the flow has collected so far.
class ReportFlowState {
  const ReportFlowState({
    this.step = ReportStep.category,
    this.category,
    this.photos = const <String>[],
    this.clientId,
    this.location,
    this.locationFailure,
    this.locating = false,
    this.note = '',
    this.submitting = false,
    this.cameraDenied = false,
    this.queued = false,
    this.outcome,
    this.ai,
    this.aiPending = false,
    this.error,
  });

  /// Current step.
  final ReportStep step;

  /// Chosen category.
  final ReportCategory? category;

  /// Stored photo paths, 1 to 3.
  final List<String> photos;

  /// Idempotency key for this report.
  final String? clientId;

  /// Point the pin is on.
  final DeviceLocation? location;

  /// Why the location lookup failed, when it did.
  final LocationFailureKind? locationFailure;

  /// A location lookup is running.
  final bool locating;

  /// Optional note.
  final String note;

  /// A submission is in flight.
  final bool submitting;

  /// Android refused the camera permission.
  final bool cameraDenied;

  /// Saved for later instead of sent.
  final bool queued;

  /// Result of a successful submission.
  final SubmitOutcome? outcome;

  /// AI verdict, once the API has analysed the photos.
  final AiSuggestion? ai;

  /// The sent screen is still waiting for the AI verdict.
  final bool aiPending;

  /// A submission failure the citizen must see.
  final ApiException? error;

  /// Whether the report has everything the API needs.
  bool get canSubmit =>
      category != null &&
      photos.isNotEmpty &&
      location != null &&
      isInsideDavanagere(location!.latitude, location!.longitude) &&
      !submitting;

  /// Copy with the fields the flow changes.
  ReportFlowState copyWith({
    ReportStep? step,
    Object? category = _unset,
    List<String>? photos,
    String? clientId,
    Object? location = _unset,
    Object? locationFailure = _unset,
    bool? locating,
    String? note,
    bool? submitting,
    bool? cameraDenied,
    bool? queued,
    Object? outcome = _unset,
    Object? ai = _unset,
    bool? aiPending,
    Object? error = _unset,
  }) {
    return ReportFlowState(
      step: step ?? this.step,
      category: category == _unset ? this.category : category as ReportCategory?,
      photos: photos ?? this.photos,
      clientId: clientId ?? this.clientId,
      location: location == _unset ? this.location : location as DeviceLocation?,
      locationFailure: locationFailure == _unset
          ? this.locationFailure
          : locationFailure as LocationFailureKind?,
      locating: locating ?? this.locating,
      note: note ?? this.note,
      submitting: submitting ?? this.submitting,
      cameraDenied: cameraDenied ?? this.cameraDenied,
      queued: queued ?? this.queued,
      outcome: outcome == _unset ? this.outcome : outcome as SubmitOutcome?,
      ai: ai == _unset ? this.ai : ai as AiSuggestion?,
      aiPending: aiPending ?? this.aiPending,
      error: error == _unset ? this.error : error as ApiException?,
    );
  }
}

const Object _unset = Object();

/// Drives category -> capture -> confirm -> sent.
///
/// Location starts fetching as soon as a category is chosen, so the confirm step
/// usually has a fix already; the citizen can still move the pin.
class ReportFlowController extends Notifier<ReportFlowState> {
  bool _disposed = false;

  @override
  ReportFlowState build() {
    ref.onDispose(() => _disposed = true);
    return const ReportFlowState();
  }

  /// Start a fresh report, optionally with the category already chosen.
  void begin({ReportCategory? category}) {
    state = ReportFlowState(clientId: newClientId());
    if (category != null) {
      chooseCategory(category);
    }
  }

  /// Pick a category and move to the camera.
  void chooseCategory(ReportCategory category) {
    state = state.copyWith(
      step: ReportStep.capture,
      category: category,
      clientId: state.clientId ?? newClientId(),
    );
    unawaited(_locate());
  }

  /// Go back one step. Returns `false` when the flow is at its first step.
  bool back() {
    if (state.step == ReportStep.capture) {
      state = state.copyWith(step: ReportStep.category);
      return true;
    }
    if (state.step == ReportStep.confirm) {
      state = state.copyWith(step: ReportStep.capture);
      return true;
    }
    return false;
  }

  Future<void> _locate() async {
    state = state.copyWith(locating: true, locationFailure: null, location: null);
    try {
      final DeviceLocation location = await ref.read(locationServiceProvider).current();
      if (_disposed) {
        return;
      }
      state = state.copyWith(
        locating: false,
        location: location,
        locationFailure: null,
      );
    } on LocationFailure catch (failure) {
      if (_disposed) {
        return;
      }
      state = state.copyWith(locating: false, locationFailure: failure.kind);
    }
  }

  /// Try the GPS fix again (retry button, or after turning GPS on).
  Future<void> retryLocation() => _locate();

  /// Take one photo; the first one moves on to the confirm step.
  Future<void> takePhoto() async {
    if (state.photos.length >= 3 || state.clientId == null) {
      return;
    }
    try {
      final String? taken = await ref.read(cameraServiceProvider).takePhoto();
      if (taken == null || _disposed) {
        return;
      }
      final String stored = await ref
          .read(photoStoreProvider)
          .persist(taken, state.clientId!, state.photos.length);
      if (_disposed) {
        return;
      }
      final List<String> photos = <String>[...state.photos, stored];
      state = state.copyWith(
        photos: photos,
        cameraDenied: false,
        step: photos.length == 1 ? ReportStep.confirm : state.step,
      );
    } on CameraFailure {
      state = state.copyWith(cameraDenied: true);
    } on Exception {
      state = state.copyWith(cameraDenied: true);
    }
  }

  /// Drop a photo from the draft.
  void removePhoto(int index) {
    final List<String> photos = <String>[...state.photos]..removeAt(index);
    state = state.copyWith(photos: photos);
  }

  /// Move the pin after the citizen dragged the map.
  void setPin(double latitude, double longitude) {
    final DeviceLocation base =
        state.location ?? DeviceLocation(latitude: latitude, longitude: longitude, accuracyM: 0);
    state = state.copyWith(location: base.moveTo(latitude, longitude));
  }

  /// Update the optional note.
  void setNote(String note) => state = state.copyWith(note: note);

  /// Send now, or queue when the phone is offline.
  ///
  /// Transient failures (no network, timeout) are queued for automatic retry with
  /// backoff; anything the server refused is shown and the draft is kept.
  Future<void> submit() async {
    final DeviceLocation? location = state.location;
    final ReportCategory? category = state.category;
    if (location == null || category == null || state.photos.isEmpty || state.submitting) {
      return;
    }

    final ReportDraft draft = ReportDraft(
      clientId: state.clientId ?? newClientId(),
      category: category,
      photoPaths: state.photos,
      latitude: location.latitude,
      longitude: location.longitude,
      accuracyM: location.accuracyM,
      note: state.note.trim().isEmpty ? null : state.note.trim(),
    );

    state = state.copyWith(submitting: true, error: null);
    try {
      final SubmitOutcome outcome = await ref.read(reportGatewayProvider).submit(draft);
      state = state.copyWith(
        step: ReportStep.sent,
        submitting: false,
        outcome: outcome,
        queued: false,
        aiPending: true,
      );
      unawaited(_pollAi(outcome.complaintId));
    } on ApiException catch (error) {
      if (error.code == 'network' || error.code == 'timeout') {
        await ref
            .read(reportQueueProvider.notifier)
            .enqueue(PendingReport.fromDraft(draft));
        if (_disposed) {
          return;
        }
        state = state.copyWith(step: ReportStep.sent, submitting: false, queued: true);
        return;
      }
      state = state.copyWith(submitting: false, error: error);
    }
  }

  /// How often the sent screen asks for the AI verdict.
  Future<void> _pollAi(int complaintId) async {
    final Duration delay = ref.read(aiSuggestionPollDelayProvider);
    for (int attempt = 0; attempt < 6; attempt += 1) {
      await Future<void>.delayed(delay);
      if (_disposed) {
        return;
      }
      try {
        final AiSuggestion? suggestion = await ref
            .read(reportGatewayProvider)
            .aiSuggestion(complaintId);
        if (_disposed) {
          return;
        }
        if (suggestion != null) {
          state = state.copyWith(ai: suggestion, aiPending: false);
          return;
        }
      } on ApiException {
        state = state.copyWith(aiPending: false);
        return;
      }
    }
    if (!_disposed) {
      state = state.copyWith(aiPending: false);
    }
  }

  /// Clear the flow (after "Done", or when leaving the screen).
  void reset() {
    state = const ReportFlowState();
  }
}

/// Report flow state.
final NotifierProvider<ReportFlowController, ReportFlowState> reportFlowProvider =
    NotifierProvider<ReportFlowController, ReportFlowState>(ReportFlowController.new);

/// Wait between AI verdict polls on the sent screen; zero in tests.
final Provider<Duration> aiSuggestionPollDelayProvider = Provider<Duration>(
  (Ref ref) => const Duration(seconds: 2),
);
