import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';

/// The phone camera, wrapped so tests never open one.
abstract class CameraService {
  /// Take a compressed photo; returns its path, or `null` when cancelled.
  ///
  /// Throws [CameraFailure] when Android refuses the camera permission.
  Future<String?> takePhoto();
}

/// Why the camera produced nothing.
class CameraFailure implements Exception {
  const CameraFailure();
}

/// Camera used by the flow; overridden with a fake in tests.
final Provider<CameraService> cameraServiceProvider = Provider<CameraService>(
  (Ref ref) => ImagePickerCameraService(),
);

/// Real camera: image_picker scales to 1600 px and re-encodes at quality 82
/// before the file ever leaves the phone.
class ImagePickerCameraService implements CameraService {
  ImagePickerCameraService({ImagePicker? picker}) : _picker = picker ?? ImagePicker();

  final ImagePicker _picker;

  @override
  Future<String?> takePhoto() async {
    try {
      final XFile? photo = await _picker.pickImage(
        source: ImageSource.camera,
        maxWidth: 1600,
        maxHeight: 1600,
        imageQuality: 82,
      );
      return photo?.path;
    } on PlatformException {
      throw const CameraFailure();
    }
  }
}
