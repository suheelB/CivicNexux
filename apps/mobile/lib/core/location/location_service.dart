import 'dart:math' as math;

import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:geolocator/geolocator.dart';

/// Reads the device position.
abstract class LocationService {
  /// Return where the phone is now.
  ///
  /// Throws [LocationFailure] when permission is missing, GPS is off, or the
  /// fix times out.
  Future<DeviceLocation> current();
}

/// Location source for the report flow; overridden in tests.
final Provider<LocationService> locationServiceProvider = Provider<LocationService>(
  (Ref ref) => GeolocatorLocationService(),
);

/// The real service: geolocator with the plugin's permission flow.
class GeolocatorLocationService implements LocationService {
  @override
  Future<DeviceLocation> current() async {
    if (!await Geolocator.isLocationServiceEnabled()) {
      throw const LocationFailure(LocationFailureKind.serviceOff);
    }

    LocationPermission permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) {
      permission = await Geolocator.requestPermission();
    }
    if (permission == LocationPermission.deniedForever) {
      throw const LocationFailure(LocationFailureKind.permissionDeniedForever);
    }
    if (permission == LocationPermission.denied) {
      throw const LocationFailure(LocationFailureKind.permissionDenied);
    }

    try {
      final Position position = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(
          accuracy: LocationAccuracy.high,
          timeLimit: Duration(seconds: 20),
        ),
      );
      return DeviceLocation(
        latitude: position.latitude,
        longitude: position.longitude,
        accuracyM: math.max(0, position.accuracy),
      );
    } on Object {
      throw const LocationFailure(LocationFailureKind.unknown);
    }
  }
}
