import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/features/report/report_flow_controller.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// Camera step: a framed viewfinder and one big shutter. The first photo moves
/// on to the confirm step.
class CaptureStep extends ConsumerWidget {
  const CaptureStep({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final CivicColors colors = CivicThemeColors.of(context);
    final ReportFlowState state = ref.watch(reportFlowProvider);

    return Padding(
      padding: const EdgeInsets.fromLTRB(
        CivicSpace.xl,
        CivicSpace.s,
        CivicSpace.xl,
        CivicSpace.xl,
      ),
      child: Column(
        children: <Widget>[
          Expanded(
            child: Container(
              width: double.infinity,
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: <Color>[
                    colors.surfaceRaised,
                    colors.surface.withValues(alpha: 0.9),
                  ],
                ),
                borderRadius: CivicRadius.lgAll,
                border: Border.all(color: colors.border),
              ),
              child: Stack(
                children: <Widget>[
                  const Positioned.fill(child: ViewfinderFrame(inset: 22)),
                  Center(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: <Widget>[
                        Container(
                          width: 96,
                          height: 96,
                          decoration: BoxDecoration(
                            color: colors.accentText.withValues(alpha: 0.10),
                            shape: BoxShape.circle,
                            border: Border.all(
                              color: colors.accentText.withValues(alpha: 0.35),
                            ),
                          ),
                          child: Center(
                            child: CivicIcon(
                              CivicGlyph.camera,
                              size: 42,
                              color: colors.accentText,
                              strokeWidth: 1.5,
                            ),
                          ),
                        ),
                        const SizedBox(height: CivicSpace.l),
                        Padding(
                          padding: const EdgeInsets.symmetric(
                            horizontal: CivicSpace.xxl,
                          ),
                          child: Text(
                            l10n.captureHint,
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              fontFamily: 'CivicSans',
                              fontFamilyFallback: const <String>['CivicSansKn'],
                              fontSize: 15,
                              height: 1.5,
                              color: colors.textSecondary,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
          if (state.cameraDenied) ...<Widget>[
            const SizedBox(height: CivicSpace.m),
            Text(
              l10n.cameraDenied,
              key: const Key('camera_denied'),
              textAlign: TextAlign.center,
              style: TextStyle(
                fontFamily: 'CivicSans',
                fontFamilyFallback: const <String>['CivicSansKn'],
                fontSize: 14,
                height: 1.5,
                color: colors.danger,
              ),
            ),
          ],
          const SizedBox(height: CivicSpace.l),
          Semantics(
            button: true,
            label: l10n.captureButton,
            child: GestureDetector(
              key: const Key('capture_photo'),
              onTap: () => ref.read(reportFlowProvider.notifier).takePhoto(),
              child: Column(
                children: <Widget>[
                  Container(
                    width: 78,
                    height: 78,
                    decoration: BoxDecoration(
                      color: colors.accent,
                      shape: BoxShape.circle,
                      boxShadow: <BoxShadow>[
                        BoxShadow(color: colors.glow, blurRadius: 24),
                      ],
                    ),
                    child: Center(
                      child: Container(
                        width: 30,
                        height: 30,
                        decoration: BoxDecoration(
                          color: colors.accentOn,
                          shape: BoxShape.circle,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: CivicSpace.s),
                  Text(
                    l10n.captureButton,
                    style: TextStyle(
                      fontFamily: 'CivicSans',
                      fontFamilyFallback: const <String>['CivicSansKn'],
                      fontSize: 15,
                      height: 1.3,
                      fontWeight: FontWeight.w600,
                      color: colors.textPrimary,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
