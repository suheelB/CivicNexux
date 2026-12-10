import 'dart:ui' show ImageFilter;

import 'package:civic_nexus/design/components/civic_button.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/motion.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:material_ui/material_ui.dart';

/// Feedback surfaces: one bottom sheet, one dialog and one snackbar look.
///
/// None of them block when a lighter answer exists: sheets for choices, dialogs
/// only for destructive confirmation, snackbars for outcomes with an optional
/// single action.

/// Opens a styled bottom sheet. Returns whatever [builder]'s flow returns.
Future<T?> showCivicSheet<T>({
  required BuildContext context,
  required String title,
  required WidgetBuilder builder,
  String? subtitle,
  bool dismissible = true,
}) {
  final CivicColors colors = CivicThemeColors.of(context);
  final bool lite = CivicEffectsScope.of(context).lite;
  return showModalBottomSheet<T>(
    context: context,
    isScrollControlled: true,
    isDismissible: dismissible,
    enableDrag: dismissible,
    backgroundColor: const Color(0x00000000),
    barrierColor: colors.scrim,
    builder: (BuildContext sheetContext) {
      final Widget panel = CivicPanel(
        lifted: true,
        radius: CivicRadius.lg,
        padding: const EdgeInsets.fromLTRB(
          CivicSpace.l,
          CivicSpace.s,
          CivicSpace.l,
          CivicSpace.l,
        ),
        child: SafeArea(
          top: false,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Center(
                child: Container(
                  width: 36,
                  height: 4,
                  margin: const EdgeInsets.only(bottom: CivicSpace.m),
                  decoration: BoxDecoration(
                    color: colors.border,
                    borderRadius: BorderRadius.circular(2),
                  ),
                ),
              ),
              Text(title, style: Theme.of(sheetContext).textTheme.titleLarge),
              if (subtitle != null) ...<Widget>[
                const SizedBox(height: CivicSpace.xs),
                Text(
                  subtitle,
                  style: Theme.of(sheetContext).textTheme.bodyMedium?.copyWith(
                    color: colors.textSecondary,
                  ),
                ),
              ],
              const SizedBox(height: CivicSpace.l),
              builder(sheetContext),
            ],
          ),
        ),
      );

      return Padding(
        padding: EdgeInsets.only(
          bottom: MediaQuery.viewInsetsOf(sheetContext).bottom,
        ),
        child: lite
            ? panel
            : ClipRRect(
                borderRadius: const BorderRadius.vertical(
                  top: Radius.circular(CivicRadius.lg),
                ),
                child: BackdropFilter(
                  filter: ImageFilter.blur(sigmaX: 18, sigmaY: 18),
                  child: panel,
                ),
              ),
      );
    },
  );
}

/// Confirmation dialog. Reserved for destructive or irreversible actions.
Future<bool> showCivicDialog({
  required BuildContext context,
  required String title,
  required String body,
  required String confirmLabel,
  required String cancelLabel,
}) async {
  final CivicColors colors = CivicThemeColors.of(context);
  final bool? result = await showDialog<bool>(
    context: context,
    barrierColor: colors.scrim,
    builder: (BuildContext dialogContext) {
      return Dialog(
        backgroundColor: colors.surfaceRaised,
        insetPadding: const EdgeInsets.symmetric(horizontal: CivicSpace.xl),
        shape: const RoundedRectangleBorder(borderRadius: CivicRadius.lgAll),
        child: Padding(
          padding: const EdgeInsets.all(CivicSpace.l),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Text(title, style: Theme.of(dialogContext).textTheme.titleLarge),
              const SizedBox(height: CivicSpace.s),
              Text(
                body,
                style: Theme.of(dialogContext).textTheme.bodyMedium?.copyWith(
                  color: colors.textSecondary,
                ),
              ),
              const SizedBox(height: CivicSpace.l),
              Row(
                mainAxisAlignment: MainAxisAlignment.end,
                children: <Widget>[
                  CivicButton(
                    label: cancelLabel,
                    variant: CivicButtonVariant.tertiary,
                    expand: false,
                    size: CivicButtonSize.regular,
                    onPressed: () => Navigator.of(dialogContext).pop(false),
                  ),
                  const SizedBox(width: CivicSpace.s),
                  CivicButton(
                    label: confirmLabel,
                    variant: CivicButtonVariant.destructive,
                    expand: false,
                    size: CivicButtonSize.regular,
                    onPressed: () => Navigator.of(dialogContext).pop(true),
                  ),
                ],
              ),
            ],
          ),
        ),
      );
    },
  );
  return result ?? false;
}

/// Tone of a snackbar.
enum CivicSnackTone { info, success, error }

/// Shows a short outcome message, optionally with one action.
void showCivicSnack(
  BuildContext context, {
  required String message,
  CivicSnackTone tone = CivicSnackTone.info,
  String? actionLabel,
  VoidCallback? onAction,
}) {
  final CivicColors colors = CivicThemeColors.of(context);
  final Color accent = switch (tone) {
    CivicSnackTone.info => colors.accentText,
    CivicSnackTone.success => colors.success,
    CivicSnackTone.error => colors.danger,
  };
  final CivicGlyph glyph = switch (tone) {
    CivicSnackTone.info => CivicGlyph.bell,
    CivicSnackTone.success => CivicGlyph.check,
    CivicSnackTone.error => CivicGlyph.warning,
  };

  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(
        backgroundColor: colors.surfaceRaised,
        duration: const Duration(seconds: 4),
        content: Row(
          children: <Widget>[
            CivicIcon(glyph, size: 18, color: accent),
            const SizedBox(width: CivicSpace.m),
            Expanded(
              child: Text(
                message,
                style: TextStyle(
                  fontFamily: 'CivicSans',
                  fontFamilyFallback: const <String>['CivicSansKn'],
                  fontSize: 14,
                  height: 1.45,
                  color: colors.textPrimary,
                ),
              ),
            ),
          ],
        ),
        action: actionLabel == null
            ? null
            : SnackBarAction(
                label: actionLabel,
                textColor: accent,
                onPressed: onAction ?? () {},
              ),
      ),
    );
}
