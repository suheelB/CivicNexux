import 'package:civic_nexus/features/report/report_flow_controller.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// Camera step: one big shutter. The first photo moves on to the confirm step.
class CaptureStep extends ConsumerWidget {
  const CaptureStep({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final ThemeData theme = Theme.of(context);
    final ReportFlowState state = ref.watch(reportFlowProvider);

    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        children: <Widget>[
          const Spacer(),
          Icon(
            Icons.photo_camera_outlined,
            size: 72,
            color: theme.colorScheme.primary,
          ),
          const SizedBox(height: 16),
          Text(
            l10n.captureHint,
            textAlign: TextAlign.center,
            style: theme.textTheme.bodyLarge,
          ),
          if (state.cameraDenied) ...<Widget>[
            const SizedBox(height: 16),
            Text(
              l10n.cameraDenied,
              key: const Key('camera_denied'),
              textAlign: TextAlign.center,
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.error,
              ),
            ),
          ],
          const Spacer(),
          SizedBox(
            width: double.infinity,
            height: 64,
            child: FilledButton.icon(
              key: const Key('capture_photo'),
              onPressed: () => ref.read(reportFlowProvider.notifier).takePhoto(),
              icon: const Icon(Icons.camera_alt, size: 28),
              label: Text(l10n.captureButton),
            ),
          ),
        ],
      ),
    );
  }
}
