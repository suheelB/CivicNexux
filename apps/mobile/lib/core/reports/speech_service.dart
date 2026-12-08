import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:speech_to_text/speech_recognition_result.dart';
import 'package:speech_to_text/speech_to_text.dart';

/// On-device dictation for the optional note.
///
/// Kannada needs an on-device Kannada recogniser; `speech_to_text` only uses one
/// when the phone ships it. `listenOnce` returns `null` in every case where no
/// text arrives, so the UI can fall back to typing.
abstract class SpeechService {
  /// Listen for one utterance and return the recognised words, or `null`.
  Future<String?> listenOnce({required String localeId});
}

/// Dictation service; overridden in tests.
final Provider<SpeechService> speechServiceProvider = Provider<SpeechService>(
  (Ref ref) => DeviceSpeechService(),
);

/// The plugin-backed service.
class DeviceSpeechService implements SpeechService {
  final SpeechToText _speech = SpeechToText();
  bool _ready = false;

  @override
  Future<String?> listenOnce({required String localeId}) async {
    _ready = _ready || await _speech.initialize();
    if (!_ready) {
      return null;
    }

    final Completer<String?> completer = Completer<String?>();
    await _speech.listen(
      listenOptions: SpeechListenOptions(
        localeId: localeId,
        listenFor: const Duration(seconds: 30),
        pauseFor: const Duration(seconds: 3),
      ),
      onResult: (SpeechRecognitionResult result) {
        if (result.finalResult && !completer.isCompleted) {
          completer.complete(result.recognizedWords);
        }
      },
    );
    return completer.future.timeout(
      const Duration(seconds: 35),
      onTimeout: () => null,
    );
  }
}
