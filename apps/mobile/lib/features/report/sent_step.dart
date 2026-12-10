import 'package:civic_nexus/core/reports/report_queue.dart';
import 'package:civic_nexus/design/components/civic_button.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/features/report/report_flow_controller.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:civic_nexus/l10n/report_labels.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

/// Result screen: either "sent, complaint #n" (with the AI verdict as it
/// arrives) or "saved on this phone, will send when online".
class SentStep extends ConsumerWidget {
  const SentStep({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final CivicColors colors = CivicThemeColors.of(context);
    final ReportFlowState state = ref.watch(reportFlowProvider);
    final ReportQueue queue = ref.read(reportQueueProvider.notifier);

    void finish() {
      ref.read(reportFlowProvider.notifier).reset();
      context.go('/home');
    }

    return Padding(
      padding: const EdgeInsets.fromLTRB(
        CivicSpace.xl,
        CivicSpace.s,
        CivicSpace.xl,
        CivicSpace.xl,
      ),
      child: Column(
        children: <Widget>[
          const Spacer(),
          Container(
            width: 118,
            height: 118,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: state.queued
                    ? <Color>[
                        colors.warning.withValues(alpha: 0.30),
                        colors.surfaceRaised,
                      ]
                    : <Color>[
                        colors.accentText.withValues(alpha: 0.34),
                        colors.surfaceRaised,
                      ],
              ),
              border: Border.all(
                color: state.queued ? colors.warning : colors.accentText,
                width: 1.4,
              ),
              boxShadow: <BoxShadow>[
                BoxShadow(color: colors.glow, blurRadius: 26),
              ],
            ),
            child: Center(
              child: state.queued
                  ? CivicIcon(
                      CivicGlyph.clock,
                      size: 46,
                      color: colors.warning,
                      strokeWidth: 1.4,
                    )
                  : Container(
                      width: 62,
                      height: 62,
                      decoration: BoxDecoration(
                        color: colors.accent,
                        shape: BoxShape.circle,
                      ),
                      child: Center(
                        child: CivicIcon(
                          CivicGlyph.check,
                          size: 30,
                          color: colors.accentOn,
                          strokeWidth: 2.2,
                        ),
                      ),
                    ),
            ),
          ),
          const SizedBox(height: CivicSpace.xl),
          Text(
            state.queued ? l10n.queuedTitle : l10n.sentTitle,
            textAlign: TextAlign.center,
            style: TextStyle(
              fontFamily: 'CivicSans',
              fontFamilyFallback: const <String>['CivicSansKn'],
              fontSize: 28,
              height: 1.25,
              fontWeight: FontWeight.w700,
              letterSpacing: -0.5,
              color: colors.textPrimary,
            ),
          ),
          const SizedBox(height: CivicSpace.s),
          Text(
            state.queued
                ? l10n.queuedBody
                : l10n.sentBody(state.outcome?.complaintId ?? 0),
            key: const Key('sent_body'),
            textAlign: TextAlign.center,
            style: TextStyle(
              fontFamily: 'CivicSans',
              fontFamilyFallback: const <String>['CivicSansKn'],
              fontSize: 15,
              height: 1.55,
              color: colors.textSecondary,
            ),
          ),
          const SizedBox(height: CivicSpace.l),
          if (state.queued)
            OutlinedButton.icon(
              key: const Key('send_queued_now'),
              onPressed: () => queue.sync(force: true),
              icon: const Icon(Icons.send_outlined, size: 18),
              label: Text(l10n.queueRetry),
            )
          else if (state.ai != null)
            Container(
              key: const Key('ai_suggestion'),
              padding: const EdgeInsets.all(CivicSpace.m),
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: <Color>[
                    colors.accentText.withValues(alpha: 0.16),
                    colors.surface.withValues(alpha: 0.8),
                  ],
                ),
                borderRadius: CivicRadius.mdAll,
                border: Border.all(
                  color: colors.accentText.withValues(alpha: 0.35),
                ),
              ),
              child: Row(
                children: <Widget>[
                  CivicIcon(
                    CivicGlyph.check,
                    size: 18,
                    color: colors.accentText,
                  ),
                  const SizedBox(width: CivicSpace.m),
                  Expanded(
                    child: Text(
                      l10n.aiSuggestion(
                        apiCategoryLabel(l10n, state.ai!.category),
                        severityLabel(l10n, state.ai!.severity),
                      ),
                      style: TextStyle(
                        fontFamily: 'CivicSans',
                        fontFamilyFallback: const <String>['CivicSansKn'],
                        fontSize: 13,
                        height: 1.5,
                        color: colors.textPrimary,
                      ),
                    ),
                  ),
                ],
              ),
            )
          else if (state.aiPending)
            Row(
              key: const Key('ai_checking'),
              mainAxisAlignment: MainAxisAlignment.center,
              children: <Widget>[
                SizedBox(
                  width: 16,
                  height: 16,
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    color: colors.accentText,
                  ),
                ),
                const SizedBox(width: CivicSpace.s),
                Text(
                  l10n.aiChecking,
                  style: TextStyle(
                    fontFamily: 'CivicSans',
                    fontFamilyFallback: const <String>['CivicSansKn'],
                    fontSize: 13,
                    color: colors.textSecondary,
                  ),
                ),
              ],
            ),
          const Spacer(),
          CivicButton(
            key: const Key('done_button'),
            label: l10n.doneButton,
            onPressed: finish,
          ),
        ],
      ),
    );
  }
}
