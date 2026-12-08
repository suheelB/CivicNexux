import 'dart:io';

import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/core/reports/speech_service.dart';
import 'package:civic_nexus/features/report/pin_map.dart';
import 'package:civic_nexus/features/report/report_flow_controller.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// Review: photos, pin on the map, accuracy, optional note, send.
class ConfirmStep extends ConsumerStatefulWidget {
  const ConfirmStep({super.key});

  @override
  ConsumerState<ConfirmStep> createState() => _ConfirmStepState();
}

class _ConfirmStepState extends ConsumerState<ConfirmStep> {
  final TextEditingController _note = TextEditingController();

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  Future<void> _speak() async {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final String localeId =
        Localizations.localeOf(context).languageCode == 'kn' ? 'kn-IN' : 'en-IN';
    final String? words = await ref
        .read(speechServiceProvider)
        .listenOnce(localeId: localeId);
    if (!mounted) {
      return;
    }
    if (words == null || words.trim().isEmpty) {
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(l10n.speechUnavailable)));
      return;
    }
    _note.text = words;
    ref.read(reportFlowProvider.notifier).setNote(words);
  }

  String _locationMessage(AppLocalizations l10n, LocationFailureKind kind) {
    return switch (kind) {
      LocationFailureKind.permissionDenied => l10n.locationPermissionDenied,
      LocationFailureKind.permissionDeniedForever => l10n.locationPermissionForever,
      LocationFailureKind.serviceOff => l10n.locationServiceOff,
      LocationFailureKind.unknown => l10n.locationFailed,
    };
  }

  @override
  Widget build(BuildContext context) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final ThemeData theme = Theme.of(context);
    final ReportFlowState state = ref.watch(reportFlowProvider);
    final ReportFlowController controller = ref.read(reportFlowProvider.notifier);
    final DeviceLocation? location = state.location;

    return ListView(
      padding: const EdgeInsets.all(16),
      children: <Widget>[
        Row(
          children: <Widget>[
            for (int index = 0; index < state.photos.length; index += 1)
              Padding(
                padding: const EdgeInsets.only(right: 8),
                child: Stack(
                  children: <Widget>[
                    ClipRRect(
                      borderRadius: BorderRadius.circular(8),
                      child: Image.file(
                        File(state.photos[index]),
                        width: 76,
                        height: 76,
                        fit: BoxFit.cover,
                        errorBuilder: (_, Object __, StackTrace? ___) => SizedBox(
                          width: 76,
                          height: 76,
                          child: Icon(Icons.image_not_supported_outlined, color: theme.colorScheme.outline),
                        ),
                      ),
                    ),
                    Positioned(
                      right: 0,
                      top: 0,
                      child: IconButton(
                        key: Key('remove_photo_$index'),
                        iconSize: 18,
                        padding: EdgeInsets.zero,
                        constraints: const BoxConstraints(),
                        onPressed: () => controller.removePhoto(index),
                        icon: const Icon(Icons.cancel),
                      ),
                    ),
                  ],
                ),
              ),
            if (state.photos.length < 3)
              OutlinedButton.icon(
                key: const Key('add_photo'),
                onPressed: controller.takePhoto,
                icon: const Icon(Icons.add_a_photo_outlined),
                label: Text(l10n.captureAnother),
              ),
          ],
        ),
        const SizedBox(height: 8),
        Text(
          l10n.photoCount(state.photos.length, 3),
          style: theme.textTheme.bodySmall?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
        const SizedBox(height: 16),
        Text(
          l10n.locationLabel,
          style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600),
        ),
        const SizedBox(height: 8),
        if (state.locating)
          Row(
            children: <Widget>[
              const SizedBox(
                width: 18,
                height: 18,
                child: CircularProgressIndicator(strokeWidth: 2),
              ),
              const SizedBox(width: 12),
              Text(l10n.loading),
            ],
          )
        else if (state.locationFailure != null)
          Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: <Widget>[
              Text(
                _locationMessage(l10n, state.locationFailure!),
                key: const Key('location_error'),
                style: theme.textTheme.bodyMedium?.copyWith(
                  color: theme.colorScheme.error,
                ),
              ),
              const SizedBox(height: 8),
              OutlinedButton(
                key: const Key('retry_location'),
                onPressed: controller.retryLocation,
                child: Text(l10n.retryLocation),
              ),
            ],
          )
        else if (location != null) ...<Widget>[
          PinMap(
            latitude: location.latitude,
            longitude: location.longitude,
            onMoved: controller.setPin,
          ),
          const SizedBox(height: 8),
          Text(
            l10n.movePinHint,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
          const SizedBox(height: 8),
          Row(
            children: <Widget>[
              Icon(
                Icons.my_location,
                size: 18,
                color: _accuracyColor(theme, location.accuracyM),
              ),
              const SizedBox(width: 6),
              Text(
                l10n.accuracyLabel(location.accuracyM.round()),
                key: const Key('accuracy_label'),
                style: theme.textTheme.bodyMedium,
              ),
            ],
          ),
          if (location.accuracyM > 50)
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: Text(
                l10n.weakGps,
                style: theme.textTheme.bodySmall?.copyWith(
                  color: theme.colorScheme.error,
                ),
              ),
            ),
          if (!isInsideDavanagere(location.latitude, location.longitude))
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                l10n.outsideCity,
                key: const Key('outside_city'),
                style: theme.textTheme.bodyMedium?.copyWith(
                  color: theme.colorScheme.error,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
        ],
        const SizedBox(height: 16),
        TextField(
          key: const Key('note_field'),
          controller: _note,
          minLines: 2,
          maxLines: 4,
          maxLength: 500,
          onChanged: controller.setNote,
          decoration: InputDecoration(
            labelText: l10n.noteLabel,
            hintText: l10n.noteHint,
            border: const OutlineInputBorder(),
            suffixIcon: IconButton(
              key: const Key('speak_note'),
              tooltip: l10n.speakNote,
              onPressed: _speak,
              icon: const Icon(Icons.mic_none),
            ),
          ),
        ),
        if (state.error != null)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Text(
              localizedApiError(l10n, state.error!),
              key: const Key('report_error'),
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.error,
              ),
            ),
          ),
        SizedBox(
          height: 56,
          child: FilledButton(
            key: const Key('submit_report'),
            onPressed: state.canSubmit ? controller.submit : null,
            child: state.submitting
                ? const SizedBox(
                    width: 22,
                    height: 22,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : Text(l10n.submitReport),
          ),
        ),
        const SizedBox(height: 24),
      ],
    );
  }

  Color _accuracyColor(ThemeData theme, double accuracyM) {
    if (accuracyM <= 20) {
      return Colors.green;
    }
    if (accuracyM <= 50) {
      return Colors.orange;
    }
    return theme.colorScheme.error;
  }
}
