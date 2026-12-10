import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/design/aurora.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/features/report/capture_step.dart';
import 'package:civic_nexus/features/report/category_step.dart';
import 'package:civic_nexus/features/report/confirm_step.dart';
import 'package:civic_nexus/features/report/report_flow_controller.dart';
import 'package:civic_nexus/features/report/sent_step.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

/// Report a problem: category -> camera -> confirm (map, note) -> sent.
class ReportPage extends ConsumerStatefulWidget {
  const ReportPage({super.key, this.category});

  /// Category preselect when opened from a home shortcut.
  final ReportCategory? category;

  @override
  ConsumerState<ReportPage> createState() => _ReportPageState();
}

class _ReportPageState extends ConsumerState<ReportPage> {
  @override
  void initState() {
    super.initState();
    Future<void>.microtask(() {
      ref.read(reportFlowProvider.notifier).begin(category: widget.category);
    });
  }

  void _onBack(ReportFlowState state) {
    if (state.step == ReportStep.category) {
      ref.read(reportFlowProvider.notifier).reset();
      context.pop();
      return;
    }
    final ReportFlowController controller = ref.read(reportFlowProvider.notifier);
    if (!controller.back()) {
      controller.reset();
      context.pop();
    }
  }

  @override
  Widget build(BuildContext context) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final CivicColors colors = CivicThemeColors.of(context);
    final ReportFlowState state = ref.watch(reportFlowProvider);

    final String title = switch (state.step) {
      ReportStep.category => l10n.reportCategoryTitle,
      ReportStep.capture => l10n.captureTitle,
      ReportStep.confirm => l10n.confirmTitle,
      ReportStep.sent => state.queued ? l10n.queuedTitle : l10n.sentTitle,
    };

    return Scaffold(
      body: AuroraBackground(
        intensity: state.step == ReportStep.sent ? 1 : 0.65,
        child: SafeArea(
          child: Column(
            children: <Widget>[
              Padding(
                padding: const EdgeInsets.fromLTRB(
                  CivicSpace.s,
                  CivicSpace.xs,
                  CivicSpace.xl,
                  CivicSpace.xs,
                ),
                child: Row(
                  children: <Widget>[
                    IconButton(
                      key: const Key('report_back'),
                      onPressed: () => _onBack(state),
                      icon: Icon(
                        Icons.arrow_back,
                        color: colors.textPrimary,
                        size: 22,
                      ),
                      tooltip: l10n.cancelLabel,
                    ),
                    const SizedBox(width: CivicSpace.xs),
                    Expanded(
                      child: Text(
                        title,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(
                          fontFamily: 'CivicSans',
                          fontFamilyFallback: const <String>['CivicSansKn'],
                          fontSize: 17,
                          height: 1.3,
                          fontWeight: FontWeight.w600,
                          color: colors.textPrimary,
                        ),
                      ),
                    ),
                    const SizedBox(width: CivicSpace.s),
                    CivicStepDots(
                      count: 3,
                      active: switch (state.step) {
                        ReportStep.category => 0,
                        ReportStep.capture => 1,
                        ReportStep.confirm => 2,
                        ReportStep.sent => 2,
                      },
                    ),
                  ],
                ),
              ),
              Expanded(
                child: switch (state.step) {
                  ReportStep.category => const CategoryStep(),
                  ReportStep.capture => const CaptureStep(),
                  ReportStep.confirm => const ConfirmStep(),
                  ReportStep.sent => const SentStep(),
                },
              ),
            ],
          ),
        ),
      ),
    );
  }
}
