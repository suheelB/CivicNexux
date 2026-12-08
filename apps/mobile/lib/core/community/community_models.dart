import 'package:civic_nexus/core/reports/report_models.dart';

/// The complaint lifecycle, as the API stores it.
enum ComplaintState {
  submitted,
  aiVerified,
  forwarded,
  dispatched,
  acknowledged,
  inProgress,
  resolved,
  reopened,
  closed,
  duplicate,
  rejected,
  unknown,
}

extension ComplaintStateApi on ComplaintState {
  /// Parse a status value; anything unrecognised becomes [ComplaintState.unknown]
  /// rather than throwing, so a new server status cannot crash an older app.
  static ComplaintState fromApiValue(String? value) {
    return switch (value) {
      'submitted' => ComplaintState.submitted,
      'ai_verified' => ComplaintState.aiVerified,
      'forwarded' => ComplaintState.forwarded,
      'dispatched' => ComplaintState.dispatched,
      'acknowledged' => ComplaintState.acknowledged,
      'in_progress' => ComplaintState.inProgress,
      'resolved' => ComplaintState.resolved,
      'reopened' => ComplaintState.reopened,
      'closed' => ComplaintState.closed,
      'duplicate' => ComplaintState.duplicate,
      'rejected' => ComplaintState.rejected,
      _ => ComplaintState.unknown,
    };
  }

  /// Whether the problem still needs work.
  bool get isOpen => const <ComplaintState>{
    ComplaintState.submitted,
    ComplaintState.aiVerified,
    ComplaintState.forwarded,
    ComplaintState.dispatched,
    ComplaintState.acknowledged,
    ComplaintState.inProgress,
    ComplaintState.reopened,
  }.contains(this);
}

/// One row of the citizen's own complaint list.
class ComplaintSummary {
  const ComplaintSummary({
    required this.id,
    required this.category,
    required this.status,
    required this.affectedCount,
    required this.createdAt,
    this.severity,
    this.wardName,
  });

  /// Complaint number.
  final int id;

  /// What the citizen reported.
  final ReportCategory category;

  /// Where it is in the lifecycle now.
  final ComplaintState status;

  /// How many people reported or supported the problem.
  final int affectedCount;

  /// When it was filed.
  final DateTime createdAt;

  /// Severity band, when the API has one.
  final String? severity;

  /// Ward name, when the API has one.
  final String? wardName;
}

/// One audit row shown on the timeline.
class TimelineEntry {
  const TimelineEntry({
    required this.eventType,
    required this.createdAt,
    this.fromStatus,
    this.toStatus,
    this.note,
  });

  /// Machine event type (`created`, `status_changed`, `ai_analyzed`, ...).
  final String eventType;

  /// When it happened.
  final DateTime createdAt;

  /// Previous status, for a status change.
  final ComplaintState? fromStatus;

  /// New status, for a status change.
  final ComplaintState? toStatus;

  /// The reason an officer or the citizen recorded, when there is one.
  final String? note;
}

/// A complaint and its story.
class ComplaintTimeline {
  const ComplaintTimeline({
    required this.complaintId,
    required this.category,
    required this.status,
    required this.affectedCount,
    required this.createdAt,
    required this.items,
    this.beforePhotoUrls = const <String>[],
    this.afterPhotoUrl,
  });

  /// Complaint number.
  final int complaintId;

  /// Category the citizen picked.
  final ReportCategory category;

  /// Current status.
  final ComplaintState status;

  /// How many people are affected.
  final int affectedCount;

  /// When it was filed.
  final DateTime createdAt;

  /// Events oldest first, exactly as the backend stores them.
  final List<TimelineEntry> items;

  /// Signed URLs of the photos taken when it was reported.
  final List<String> beforePhotoUrls;

  /// Signed URL of the proof photo, once the work is done.
  final String? afterPhotoUrl;
}

/// One open problem on the nearby map.
class NearbyIssue {
  const NearbyIssue({
    required this.id,
    required this.category,
    required this.status,
    required this.latitude,
    required this.longitude,
    required this.affectedCount,
    required this.createdAt,
  });

  /// Complaint number.
  final int id;

  /// What is wrong.
  final ReportCategory category;

  /// Its status.
  final ComplaintState status;

  /// Coarse latitude (three decimals, about 110 m).
  final double latitude;

  /// Coarse longitude.
  final double longitude;

  /// How many people reported or supported it.
  final int affectedCount;

  /// When it was filed.
  final DateTime createdAt;
}

/// The result of "I have this problem too".
class UpvoteResult {
  const UpvoteResult({required this.affectedCount, required this.counted});

  /// Count after the call.
  final int affectedCount;

  /// `false` when this citizen had already supported it.
  final bool counted;
}

/// One ward on the transparency screen.
class WardStat {
  const WardStat({
    required this.code,
    required this.wardNumber,
    required this.nameEn,
    required this.nameKn,
    required this.openCount,
    required this.resolvedCount,
    this.avgResolutionHours,
  });

  /// Stable code, for example `W01`.
  final String code;

  /// Official number.
  final int wardNumber;

  /// Name in English.
  final String nameEn;

  /// Name in Kannada.
  final String nameKn;

  /// Complaints still open.
  final int openCount;

  /// Complaints resolved.
  final int resolvedCount;

  /// Mean hours from report to resolution, or `null` when nothing is resolved yet.
  final double? avgResolutionHours;
}

/// One citizen notification, as stored by the API.
class AppNotification {
  const AppNotification({
    required this.id,
    required this.complaintId,
    required this.title,
    required this.body,
    required this.createdAt,
  });

  /// Notification id.
  final int id;

  /// Complaint the message is about; this is what a tap deep-links to.
  final int complaintId;

  /// Already-localized title.
  final String title;

  /// Already-localized body.
  final String body;

  /// When it was written.
  final DateTime createdAt;
}

/// Short numeric date, e.g. `8/12/2026`, without locale state to load.
String shortDate(DateTime value) => '${value.day}/${value.month}/${value.year}';

/// Parse an ISO-8601 timestamp, defaulting to now on malformed input.
DateTime parseTimestamp(Object? value) {
  if (value is String) {
    return DateTime.tryParse(value)?.toLocal() ?? DateTime.now();
  }
  return DateTime.now();
}

/// Read a category value, defaulting to other.
ReportCategory parseCategory(Object? value) {
  if (value is String) {
    return ReportCategoryApi.fromApiValue(value) ?? ReportCategory.other;
  }
  return ReportCategory.other;
}
