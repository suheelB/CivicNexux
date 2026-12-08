import 'dart:math' as math;

/// The categories a citizen can pick, matching the API's `ComplaintCategory`.
enum ReportCategory { pothole, roadDamage, garbage, drainage, waterLogging, other }

extension ReportCategoryApi on ReportCategory {
  /// Value the API stores for this category.
  String get apiValue => switch (this) {
    ReportCategory.pothole => 'pothole',
    ReportCategory.roadDamage => 'road_damage',
    ReportCategory.garbage => 'garbage',
    ReportCategory.drainage => 'drainage',
    ReportCategory.waterLogging => 'water_logging',
    ReportCategory.other => 'other',
  };

  /// Parse a category value returned by the API.
  static ReportCategory? fromApiValue(String value) {
    for (final ReportCategory category in ReportCategory.values) {
      if (category.apiValue == value) {
        return category;
      }
    }
    return null;
  }
}

/// Coarse Davanagere City Corporation bounding box.
///
/// The ward polygons in PostGIS are authoritative; this box only catches the
/// obvious "I am in Bengaluru" case before a photo is uploaded.
const double davanagereMinLat = 14.42;
const double davanagereMaxLat = 14.52;
const double davanagereMinLng = 75.89;
const double davanagereMaxLng = 76.01;

/// Whether a point is inside the coarse city box.
bool isInsideDavanagere(double latitude, double longitude) {
  return latitude >= davanagereMinLat &&
      latitude <= davanagereMaxLat &&
      longitude >= davanagereMinLng &&
      longitude <= davanagereMaxLng;
}

/// A device position with its horizontal accuracy.
class DeviceLocation {
  const DeviceLocation({
    required this.latitude,
    required this.longitude,
    required this.accuracyM,
  });

  /// WGS84 latitude.
  final double latitude;

  /// WGS84 longitude.
  final double longitude;

  /// Reported accuracy radius, metres.
  final double accuracyM;

  /// Copy with a new point, keeping the accuracy (used when the pin is dragged).
  DeviceLocation moveTo(double lat, double lng) {
    return DeviceLocation(latitude: lat, longitude: lng, accuracyM: accuracyM);
  }
}

/// Why a location lookup failed.
enum LocationFailureKind { permissionDenied, permissionDeniedForever, serviceOff, unknown }

/// A location lookup that did not produce a point.
class LocationFailure implements Exception {
  const LocationFailure(this.kind);

  /// Stable reason the UI turns into a localized message.
  final LocationFailureKind kind;

  @override
  String toString() => 'LocationFailure($kind)';
}

/// The details a report needs before it can be submitted.
class ReportDraft {
  const ReportDraft({
    required this.clientId,
    required this.category,
    required this.photoPaths,
    required this.latitude,
    required this.longitude,
    this.accuracyM,
    this.note,
  });

  /// Idempotency key, generated once per draft.
  final String clientId;

  /// Category the citizen chose.
  final ReportCategory category;

  /// Compressed photo files, 1 to 3.
  final List<String> photoPaths;

  /// WGS84 latitude.
  final double latitude;

  /// WGS84 longitude.
  final double longitude;

  /// GPS accuracy in metres, when known.
  final double? accuracyM;

  /// Optional note, in whichever language the citizen typed.
  final String? note;
}

/// What a successful submission returns.
class SubmitOutcome {
  const SubmitOutcome({required this.complaintId});

  /// Complaint number the API assigned.
  final int complaintId;
}

/// The AI verdict for a complaint, once the API has analysed it.
class AiSuggestion {
  const AiSuggestion({
    required this.category,
    required this.severity,
    this.score,
  });

  /// Category the model picked, as the API's value.
  final String category;

  /// Severity band: low, medium, high or critical.
  final String severity;

  /// 0-100 severity score.
  final int? score;
}

/// A one-off random id, short enough for the API's 64-character limit.
String newClientId() {
  final int stamp = DateTime.now().microsecondsSinceEpoch;
  final int salt = math.Random().nextInt(1 << 30);
  return '$stamp-$salt';
}
