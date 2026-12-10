import 'dart:io';

import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/core/reports/speech_service.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/tokens.dart';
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
    final CivicColors colors = CivicThemeColors.of(context);
    final ReportFlowState state = ref.watch(reportFlowProvider);
    final ReportFlowController controller = ref.read(reportFlowProvider.notifier);
    final DeviceLocation? location = state.location;

    return ListView(
      padding: const EdgeInsets.fromLTRB(
        CivicSpace.xl,
        CivicSpace.s,
        CivicSpace.xl,
        CivicSpace.xxl,
      ),
      children: <Widget>[
        SizedBox(
          height: 86,
          child: ListView(
            scrollDirection: Axis.horizontal,
            children: <Widget>[
              for (int index = 0; index < state.photos.length; index += 1)
                Padding(
                  padding: const EdgeInsets.only(right: CivicSpace.s),
                  child: Stack(
                    clipBehavior: Clip.none,
                    children: <Widget>[
                      ClipRRect(
                        borderRadius: CivicRadius.mdAll,
                        child: Image.file(
                          File(state.photos[index]),
                          width: 84,
                          height: 84,
                          fit: BoxFit.cover,
                          errorBuilder:
                              (_, Object __, StackTrace? ___) => Container(
                                width: 84,
                                height: 84,
                                color: colors.surfaceRaised,
                                child: CivicIcon(
                                  CivicGlyph.camera,
                                  size: 24,
                                  color: colors.textSecondary,
                                ),
                              ),
                        ),
                      ),
                      Positioned(
                        right: -4,
                        top: -4,
                        child: GestureDetector(
                          key: Key('remove_photo_$index'),
                          onTap: () => controller.removePhoto(index),
                          child: Container(
                            width: 24,
                            height: 24,
                            decoration: BoxDecoration(
                              color: colors.surface,
                              shape: BoxShape.circle,
                              border: Border.all(color: colors.border),
                            ),
                            child: Center(
                              child: Icon(
                                Icons.close,
                                size: 13,
                                color: colors.textPrimary,
                              ),
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              if (state.photos.length < 3)
                GestureDetector(
                  key: const Key('add_photo'),
                  onTap: controller.takePhoto,
                  child: Container(
                    width: 84,
                    height: 84,
                    decoration: BoxDecoration(
                      color: colors.accentText.withValues(alpha: 0.08),
                      borderRadius: CivicRadius.mdAll,
                      border: Border.all(
                        color: colors.accentText.withValues(alpha: 0.45),
                      ),
                    ),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: <Widget>[
                        CivicIcon(
                          CivicGlyph.camera,
                          size: 22,
                          color: colors.accentText,
                        ),
                        const SizedBox(height: 2),
                        Text(
                          l10n.captureAnother,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            fontFamily: 'CivicSans',
                            fontFamilyFallback: const <String>['CivicSansKn'],
                            fontSize: 9,
                            color: colors.accentText,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
            ],
          ),
        ),
        const SizedBox(height: CivicSpace.xs),
        Text(
          l10n.photoCount(state.photos.length, 3),
          style: TextStyle(
            fontFamily: 'CivicMono',
            fontSize: 11,
            height: 1.4,
            color: colors.textSecondary,
          ),
        ),
        const SizedBox(height: CivicSpace.l),
        Text(
          l10n.locationLabel,
          style: TextStyle(
            fontFamily: 'CivicSans',
            fontFamilyFallback: const <String>['CivicSansKn'],
            fontSize: 17,
            height: 1.3,
            fontWeight: FontWeight.w600,
            color: colors.textPrimary,
          ),
        ),
        const SizedBox(height: CivicSpace.s),
        if (state.locating)
          Row(
            children: <Widget>[
              SizedBox(
                width: 18,
                height: 18,
                child: CircularProgressIndicator(
                  strokeWidth: 2,
                  color: colors.accentText,
                ),
              ),
              const SizedBox(width: CivicSpace.m),
              Text(
                l10n.loading,
                style: TextStyle(
                  fontFamily: 'CivicSans',
                  fontFamilyFallback: const <String>['CivicSansKn'],
                  fontSize: 14,
                  color: colors.textSecondary,
                ),
              ),
            ],
          )
        else if (state.locationFailure != null)
          CivicPanel(
            padding: const EdgeInsets.all(CivicSpace.l),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: <Widget>[
                Text(
                  _locationMessage(l10n, state.locationFailure!),
                  key: const Key('location_error'),
                  style: TextStyle(
                    fontFamily: 'CivicSans',
                    fontFamilyFallback: const <String>['CivicSansKn'],
                    fontSize: 14,
                    height: 1.5,
                    color: colors.danger,
                  ),
                ),
                const SizedBox(height: CivicSpace.m),
                OutlinedButton(
                  key: const Key('retry_location'),
                  onPressed: controller.retryLocation,
                  child: Text(l10n.retryLocation),
                ),
              ],
            ),
          )
        else if (location != null) ...<Widget>[
          ClipRRect(
            borderRadius: CivicRadius.lgAll,
            child: PinMap(
              latitude: location.latitude,
              longitude: location.longitude,
              onMoved: controller.setPin,
            ),
          ),
          const SizedBox(height: CivicSpace.s),
          Text(
            l10n.movePinHint,
            style: TextStyle(
              fontFamily: 'CivicSans',
              fontFamilyFallback: const <String>['CivicSansKn'],
              fontSize: 12,
              height: 1.5,
              color: colors.textSecondary,
            ),
          ),
          const SizedBox(height: CivicSpace.m),
          Row(
            children: <Widget>[
              AccuracyRing(accuracyM: location.accuracyM),
              const SizedBox(width: CivicSpace.m),
              Expanded(
                child: Text(
                  l10n.accuracyLabel(location.accuracyM.round()),
                  key: const Key('accuracy_label'),
                  style: TextStyle(
                    fontFamily: 'CivicSans',
                    fontFamilyFallback: const <String>['CivicSansKn'],
                    fontSize: 14,
                    color: colors.textPrimary,
                  ),
                ),
              ),
              if (location.accuracyM > 50)
                Flexible(
                  child: Text(
                    l10n.weakGps,
                    maxLines: 2,
                    textAlign: TextAlign.end,
                    style: TextStyle(
                      fontFamily: 'CivicSans',
                      fontFamilyFallback: const <String>['CivicSansKn'],
                      fontSize: 11,
                      height: 1.3,
                      color: colors.danger,
                    ),
                  ),
                ),
            ],
          ),
          if (!isInsideDavanagere(location.latitude, location.longitude))
            Padding(
              padding: const EdgeInsets.only(top: CivicSpace.s),
              child: Text(
                l10n.outsideCity,
                key: const Key('outside_city'),
                style: TextStyle(
                  fontFamily: 'CivicSans',
                  fontFamilyFallback: const <String>['CivicSansKn'],
                  fontSize: 14,
                  height: 1.5,
                  color: colors.danger,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
        ],
        const SizedBox(height: CivicSpace.l),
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
            suffixIcon: IconButton(
              key: const Key('speak_note'),
              tooltip: l10n.speakNote,
              onPressed: _speak,
              icon: Icon(Icons.mic_none, color: colors.accentText),
            ),
          ),
        ),
        if (state.error != null)
          Padding(
            padding: const EdgeInsets.only(bottom: CivicSpace.s),
            child: Text(
              localizedApiError(l10n, state.error!),
              key: const Key('report_error'),
              style: TextStyle(
                fontFamily: 'CivicSans',
                fontFamilyFallback: const <String>['CivicSansKn'],
                fontSize: 14,
                height: 1.5,
                color: colors.danger,
              ),
            ),
          ),
        const SizedBox(height: CivicSpace.s),
        FilledButton(
          key: const Key('submit_report'),
          onPressed: state.canSubmit ? controller.submit : null,
          child: state.submitting
              ? SizedBox(
                  width: 20,
                  height: 20,
                  child: CircularProgressIndicator(
                    strokeWidth: 2.2,
                    color: colors.accentOn,
                  ),
                )
              : Text(l10n.submitReport),
        ),
      ],
    );
  }
}
