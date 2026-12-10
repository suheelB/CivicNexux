import 'package:civic_nexus/core/onboarding/onboarding_controller.dart';
import 'package:civic_nexus/design/aurora.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// DPDP Act consent screen: what is collected, why, and how to delete it.
///
/// The accept button stays disabled until the row is ticked, and the acceptance
/// is recorded locally for the exact consent version the API expects.
class ConsentPage extends ConsumerStatefulWidget {
  const ConsentPage({super.key});

  @override
  ConsumerState<ConsentPage> createState() => _ConsentPageState();
}

class _ConsentPageState extends ConsumerState<ConsentPage> {
  bool _accepted = false;

  @override
  Widget build(BuildContext context) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final CivicColors colors = CivicThemeColors.of(context);

    return Scaffold(
      body: AuroraBackground(
        child: SafeArea(
          child: Column(
            children: <Widget>[
              Expanded(
                child: ListView(
                  padding: const EdgeInsets.fromLTRB(
                    CivicSpace.xl,
                    CivicSpace.l,
                    CivicSpace.xl,
                    CivicSpace.l,
                  ),
                  children: <Widget>[
                    Row(
                      children: <Widget>[
                        const CivicBrandMark(size: 36),
                        const Spacer(),
                        const CivicStepDots(count: 3, active: 1),
                      ],
                    ),
                    const SizedBox(height: CivicSpace.xxl),
                    CivicHeadline(text: l10n.consentTitle),
                    const SizedBox(height: CivicSpace.m),
                    Text(
                      l10n.consentIntro,
                      style: TextStyle(
                        fontFamily: 'CivicSans',
                        fontFamilyFallback: const <String>['CivicSansKn'],
                        fontSize: 16,
                        height: 1.55,
                        color: colors.textSecondary,
                      ),
                    ),
                    const SizedBox(height: CivicSpace.xl),
                    _ConsentPoint(
                      glyph: CivicGlyph.pin,
                      text: l10n.consentPointLocation,
                    ),
                    _ConsentPoint(
                      glyph: CivicGlyph.camera,
                      text: l10n.consentPointPhotos,
                    ),
                    _ConsentPoint(
                      glyph: CivicGlyph.lock,
                      text: l10n.consentPointPhone,
                    ),
                    _ConsentPoint(
                      glyph: CivicGlyph.warning,
                      text: l10n.consentPointDelete,
                    ),
                  ],
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(
                  CivicSpace.xl,
                  CivicSpace.s,
                  CivicSpace.xl,
                  CivicSpace.xl,
                ),
                child: Column(
                  children: <Widget>[
                    // The tick sits above the action so it is always visible,
                    // never buried at the end of the notice.
                    _CheckRow(
                      accepted: _accepted,
                      label: l10n.consentCheckbox,
                      onTap: () => setState(() => _accepted = !_accepted),
                    ),
                    const SizedBox(height: CivicSpace.s),
                    FilledButton(
                  key: const Key('consent_accept'),
                      onPressed: _accepted
                          ? () => ref
                                .read(onboardingControllerProvider.notifier)
                                .acceptConsent()
                          : null,
                      child: Text(l10n.consentAccept),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// One plain-language point in a quiet panel, readable by low-literacy users.
class _ConsentPoint extends StatelessWidget {
  const _ConsentPoint({required this.glyph, required this.text});

  final CivicGlyph glyph;
  final String text;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: CivicSpace.s),
      child: Container(
        padding: const EdgeInsets.all(CivicSpace.m),
        decoration: BoxDecoration(
          color: colors.surface.withValues(alpha: 0.72),
          borderRadius: CivicRadius.mdAll,
          border: Border.all(color: colors.border),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Container(
              width: 32,
              height: 32,
              decoration: BoxDecoration(
                color: colors.accentText.withValues(alpha: 0.12),
                borderRadius: BorderRadius.circular(CivicRadius.sm),
              ),
              child: Center(
                child: CivicIcon(glyph, size: 18, color: colors.accentText),
              ),
            ),
            const SizedBox(width: CivicSpace.m),
            Expanded(
              child: Text(
                text,
                style: TextStyle(
                  fontFamily: 'CivicSans',
                  fontFamilyFallback: const <String>['CivicSansKn'],
                  fontSize: 14,
                  height: 1.55,
                  color: colors.textPrimary,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// The one tick that unlocks the primary action. The whole row is the target.
class _CheckRow extends StatelessWidget {
  const _CheckRow({
    required this.accepted,
    required this.label,
    required this.onTap,
  });

  final bool accepted;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Semantics(
      checked: accepted,
      label: label,
      child: GestureDetector(
        key: const Key('consent_checkbox'),
        behavior: HitTestBehavior.opaque,
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: CivicSpace.s),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              AnimatedContainer(
                duration: CivicDuration.base,
                curve: CivicCurves.emphasised,
                width: 26,
                height: 26,
                decoration: BoxDecoration(
                  color: accepted ? colors.accent : const Color(0x00000000),
                  borderRadius: BorderRadius.circular(CivicRadius.sm),
                  border: Border.all(
                    color: accepted ? colors.accent : colors.textSecondary,
                    width: 1.6,
                  ),
                ),
                child: accepted
                    ? Center(
                        child: CivicIcon(
                          CivicGlyph.check,
                          size: 15,
                          color: colors.accentOn,
                          strokeWidth: 2.4,
                        ),
                      )
                    : null,
              ),
              const SizedBox(width: CivicSpace.m),
              Expanded(
                child: Text(
                  label,
                  style: TextStyle(
                    fontFamily: 'CivicSans',
                    fontFamilyFallback: const <String>['CivicSansKn'],
                    fontSize: 14,
                    height: 1.5,
                    color: colors.textPrimary,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
