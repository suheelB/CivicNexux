import 'dart:async';
import 'dart:io';

import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

/// Copies a captured photo somewhere the OS will not clear overnight.
abstract class PhotoStore {
  /// Store [sourcePath] for [clientId] as photo [index]; returns the new path.
  Future<String> persist(String sourcePath, String clientId, int index);

  /// Delete every stored photo of a report.
  Future<void> deleteAll(String clientId);
}

/// The real store: application support directory, one folder per report.
class AppSupportPhotoStore implements PhotoStore {
  AppSupportPhotoStore({Future<Directory> Function()? baseDirectory})
    : _baseDirectory = baseDirectory ?? getApplicationSupportDirectory;

  final Future<Directory> Function() _baseDirectory;

  Future<Directory> _reportDir(String clientId) async {
    final Directory base = await _baseDirectory();
    final Directory dir = Directory(p.join(base.path, 'reports', clientId));
    if (!await dir.exists()) {
      await dir.create(recursive: true);
    }
    return dir;
  }

  @override
  Future<String> persist(String sourcePath, String clientId, int index) async {
    final Directory dir = await _reportDir(clientId);
    final String target = p.join(dir.path, 'photo_$index.jpg');
    await File(sourcePath).copy(target);
    return target;
  }

  @override
  Future<void> deleteAll(String clientId) async {
    final Directory dir = await _reportDir(clientId);
    if (await dir.exists()) {
      await dir.delete(recursive: true);
    }
  }
}
