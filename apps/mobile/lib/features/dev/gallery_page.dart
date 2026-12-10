import 'package:civic_nexus/core/locale/locale_controller.dart';
import 'package:civic_nexus/design/aurora.dart';
import 'package:civic_nexus/design/components/civic_bottom_nav.dart';
import 'package:civic_nexus/design/components/civic_button.dart';
import 'package:civic_nexus/design/components/civic_category_tile.dart';
import 'package:civic_nexus/design/components/civic_complaint_card.dart';
import 'package:civic_nexus/design/components/civic_feedback.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/components/civic_severity.dart';
import 'package:civic_nexus/design/components/civic_states.dart';
import 'package:civic_nexus/design/components/civic_timeline.dart';
import 'package:civic_nexus/design/components/civic_toggles.dart';
import 'package:civic_nexus/design/theme.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// Debug-only gallery: every design-system component in the current theme,
/// language and motion setting.
///
/// Reachable at `/dev/gallery` in debug builds only. This screen is the review
/// surface for the design system before any product screen is redesigned.
class GalleryPage extends ConsumerStatefulWidget {
  const GalleryPage({super.key});

  @override
  ConsumerState<GalleryPage> createState() => _GalleryPageState();
}

class _GalleryPageState extends ConsumerState<GalleryPage> {
  int _selectedCategory = 0;
  int _navIndex = 0;

  @override
  Widget build(BuildContext context) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final Locale locale = ref.watch(localeControllerProvider);
    final AppLocalizations other = lookupAppLocalizations(
      locale.languageCode == 'kn' ? const Locale('en') : const Locale('kn'),
    );
    final bool reduceMotion = ref.watch(reduceMotionProvider);
    final bool lite = ref.watch(liteEffectsProvider);
    final CivicColors colors = CivicThemeColors.of(context);
    final bool dark = Theme.of(context).brightness == Brightness.dark;

    return Scaffold(
      body: SafeArea(
        child: ListView(
          key: const Key('gallery_list'),
          padding: const EdgeInsets.fromLTRB(
            CivicSpace.l,
            CivicSpace.l,
            CivicSpace.l,
            CivicSpace.xxxl,
          ),
          children: <Widget>[
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: <Widget>[
                      Text(l10n.galleryTitle,
                          style: Theme.of(context).textTheme.displayMedium),
                      const SizedBox(height: CivicSpace.xs),
                      Text(
                        l10n.galleryIntro,
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: CivicSpace.m),
                CivicThemeToggle(
                  isDark: dark,
                  semanticLabel: l10n.galleryThemeLabel,
                  onPressed: () => ref.read(appThemeProvider.notifier).cycle(),
                ),
              ],
            ),
            const SizedBox(height: CivicSpace.l),
            Row(
              children: <Widget>[
                CivicLanguageToggle(
                  kannadaSelected: locale.languageCode == 'kn',
                  semanticLabel: l10n.languageLabel,
                  onChanged: (bool kn) => ref
                      .read(localeControllerProvider.notifier)
                      .setLocale(Locale(kn ? 'kn' : 'en')),
                ),
                const SizedBox(width: CivicSpace.m),
                Expanded(
                  child: Text(
                    l10n.galleryLanguageHint,
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ),
              ],
            ),
            const SizedBox(height: CivicSpace.s),
            _SwitchRow(
              label: l10n.galleryMotionLabel,
              value: reduceMotion,
              onChanged: (bool value) =>
                  ref.read(reduceMotionProvider.notifier).setEnabled(value),
            ),
            _SwitchRow(
              label: l10n.galleryLiteLabel,
              value: lite,
              onChanged: (bool value) =>
                  ref.read(liteEffectsProvider.notifier).setEnabled(value),
            ),

            // ---- Colour roles ------------------------------------------------
            _Section(
              title: l10n.gallerySectionColors,
              child: Wrap(
                spacing: CivicSpace.s,
                runSpacing: CivicSpace.s,
                children: <Widget>[
                  for (final MapEntry<String, Color> entry in <String, Color>{
                    'bg': colors.bg,
                    'surface': colors.surface,
                    'surface-raised': colors.surfaceRaised,
                    'border': colors.border,
                    'text-primary': colors.textPrimary,
                    'text-secondary': colors.textSecondary,
                    'accent': colors.accent,
                    'accent-on': colors.accentOn,
                    'success': colors.success,
                    'warning': colors.warning,
                    'danger': colors.danger,
                    'severity-1': colors.severityLow,
                    'severity-2': colors.severityMedium,
                    'severity-3': colors.severityHigh,
                    'severity-4': colors.severityCritical,
                  }.entries)
                    _Swatch(name: entry.key, color: entry.value),
                ],
              ),
            ),

            // ---- Type scale ---------------------------------------------------
            _Section(
              title: l10n.gallerySectionType,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  _TypeRow(
                    name: 'display',
                    child: Text('DVG-1041',
                        style: Theme.of(context).textTheme.displayLarge),
                  ),
                  _TypeRow(
                    name: 'title',
                    child: Text(l10n.galleryTitle,
                        style: Theme.of(context).textTheme.titleLarge),
                  ),
                  _TypeRow(
                    name: 'body / kn',
                    child: Text(other.appName,
                        style: Theme.of(context).textTheme.bodyLarge),
                  ),
                  _TypeRow(
                    name: 'label',
                    child: Text(l10n.tagline,
                        style: Theme.of(context).textTheme.labelLarge),
                  ),
                  _TypeRow(
                    name: 'caption',
                    child: Text(l10n.scopeNote,
                        style: Theme.of(context).textTheme.bodySmall),
                  ),
                  _TypeRow(
                    name: 'mono',
                    child: Text('14.46440 N · 75.92180 E',
                        style: Theme.of(context).textTheme.bodySmall?.copyWith(
                              fontFamily: 'CivicMono',
                              fontSize: CivicTypeSize.mono,
                              color: colors.textPrimary,
                              fontFeatures: const <FontFeature>[
                                FontFeature.tabularFigures(),
                              ],
                            )),
                  ),
                ],
              ),
            ),

            // ---- Buttons ------------------------------------------------------
            _Section(
              title: l10n.gallerySectionButtons,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: <Widget>[
                  CivicButton(
                    key: const Key('gallery_primary'),
                    label: l10n.reportProblem,
                    icon: CivicGlyph.camera,
                    onPressed: () => showCivicSnack(
                      context,
                      message: l10n.meTooDone,
                      tone: CivicSnackTone.success,
                    ),
                  ),
                  const SizedBox(height: CivicSpace.m),
                  CivicButton(
                    label: l10n.gallerySecondaryLabel,
                    variant: CivicButtonVariant.secondary,
                    icon: CivicGlyph.pin,
                    onPressed: () {},
                  ),
                  const SizedBox(height: CivicSpace.m),
                  Row(
                    children: <Widget>[
                      CivicButton(
                        label: l10n.galleryTertiaryLabel,
                        variant: CivicButtonVariant.tertiary,
                        expand: false,
                        size: CivicButtonSize.regular,
                        onPressed: () {},
                      ),
                      const Spacer(),
                      CivicButton(
                        label: l10n.settingsDeleteData,
                        variant: CivicButtonVariant.destructive,
                        expand: false,
                        size: CivicButtonSize.regular,
                        onPressed: () {},
                      ),
                    ],
                  ),
                  const SizedBox(height: CivicSpace.m),
                  CivicButton(
                    label: l10n.submitting,
                    loading: true,
                    onPressed: null,
                  ),
                  const SizedBox(height: CivicSpace.s),
                  CivicButton(
                    label: l10n.submitReport,
                    icon: CivicGlyph.camera,
                    disabledReason: l10n.galleryDisabledReason,
                    onPressed: null,
                  ),
                ],
              ),
            ),

            // ---- Toggles ------------------------------------------------------
            _Section(
              title: l10n.gallerySectionToggles,
              child: Row(
                children: <Widget>[
                  CivicLanguageToggle(
                    kannadaSelected: locale.languageCode == 'kn',
                    semanticLabel: l10n.languageLabel,
                    onChanged: (bool kn) => ref
                        .read(localeControllerProvider.notifier)
                        .setLocale(Locale(kn ? 'kn' : 'en')),
                  ),
                  const Spacer(),
                  CivicSwitch(
                    value: reduceMotion,
                    semanticLabel: l10n.galleryMotionLabel,
                    onChanged: (bool value) => ref
                        .read(reduceMotionProvider.notifier)
                        .setEnabled(value),
                  ),
                ],
              ),
            ),

            // ---- Categories ---------------------------------------------------
            _Section(
              title: l10n.gallerySectionCategories,
              child: Wrap(
                spacing: CivicSpace.m,
                runSpacing: CivicSpace.m,
                children: <Widget>[
                  for (int i = 0; i < 4; i++)
                    SizedBox(
                      width: 160,
                      child: CivicCategoryTile(
                        glyph: <CivicGlyph>[
                          CivicGlyph.pothole,
                          CivicGlyph.garbage,
                          CivicGlyph.drainage,
                          CivicGlyph.road,
                        ][i],
                        label: <String>[
                          l10n.categoryPothole,
                          l10n.categoryGarbage,
                          l10n.categoryDrainage,
                          l10n.categoryRoadDamage,
                        ][i],
                        secondaryLabel: <String>[
                          other.categoryPothole,
                          other.categoryGarbage,
                          other.categoryDrainage,
                          other.categoryRoadDamage,
                        ][i],
                        selected: _selectedCategory == i,
                        onTap: () => setState(() => _selectedCategory = i),
                      ),
                    ),
                ],
              ),
            ),

            // ---- Severity -----------------------------------------------------
            _Section(
              title: l10n.gallerySectionSeverity,
              child: Column(
                children: <Widget>[
                  for (final (Severity severity, int score, String label)
                      in <(Severity, int, String)>[
                    (Severity.low, 18, l10n.severityLow),
                    (Severity.medium, 46, l10n.severityMedium),
                    (Severity.high, 72, l10n.severityHigh),
                    (Severity.critical, 94, l10n.severityCritical),
                  ]) ...<Widget>[
                    CivicSeverityMeter(
                      severity: severity,
                      score: score,
                      label: label,
                    ),
                    const SizedBox(height: CivicSpace.l),
                  ],
                  Wrap(
                    spacing: CivicSpace.s,
                    runSpacing: CivicSpace.s,
                    children: <Widget>[
                      for (final (Severity severity, String label)
                          in <(Severity, String)>[
                        (Severity.low, l10n.severityLow),
                        (Severity.medium, l10n.severityMedium),
                        (Severity.high, l10n.severityHigh),
                        (Severity.critical, l10n.severityCritical),
                      ])
                        CivicSeverityChip(severity: severity, label: label),
                    ],
                  ),
                ],
              ),
            ),

            // ---- Complaint card ----------------------------------------------
            _Section(
              title: l10n.gallerySectionCard,
              child: Column(
                children: <Widget>[
                  CivicComplaintCard(
                    key: const Key('gallery_card_active'),
                    complaintId: 'DVG-1041',
                    title: l10n.categoryPothole,
                    statusLabel: l10n.statusForwarded,
                    wardLabel: 'W01',
                    slaLabel: l10n.gallerySlaDue,
                    slaProgress: 0.42,
                    thumbnail: const _Thumb(glyph: CivicGlyph.pothole),
                    onTap: () {},
                    onUpvote: () =>
                        showCivicSnack(context, message: l10n.meTooDone),
                    onReopen: () =>
                        showCivicSnack(context, message: l10n.reopenDone),
                  ),
                  const SizedBox(height: CivicSpace.m),
                  CivicComplaintCard(
                    key: const Key('gallery_card_late'),
                    complaintId: 'DVG-1088',
                    title: l10n.categoryDrainage,
                    statusLabel: l10n.statusInProgress,
                    wardLabel: 'W27',
                    slaLabel: l10n.gallerySlaOverdue,
                    slaProgress: 1,
                    tone: CivicStatusTone.waiting,
                    thumbnail: const _Thumb(glyph: CivicGlyph.drainage),
                    onTap: () {},
                  ),
                  const SizedBox(height: CivicSpace.m),
                  CivicComplaintCard(
                    key: const Key('gallery_card_resolved'),
                    complaintId: 'DVG-0992',
                    title: l10n.categoryGarbage,
                    statusLabel: l10n.statusResolved,
                    wardLabel: 'W12',
                    tone: CivicStatusTone.resolved,
                    onTap: () {},
                  ),
                ],
              ),
            ),

            // ---- Timeline + photos -------------------------------------------
            _Section(
              title: l10n.gallerySectionTimeline,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  CivicBeforeAfterSlider(
                    before: const _Thumb(glyph: CivicGlyph.pothole, big: true),
                    after: const _Thumb(glyph: CivicGlyph.road, big: true),
                    beforeLabel: l10n.beforePhotoLabel,
                    afterLabel: l10n.afterPhotoLabel,
                  ),
                  const SizedBox(height: CivicSpace.l),
                  CivicTimeline(
                    entries: <CivicTimelineEntry>[
                      CivicTimelineEntry(
                        title: l10n.eventCreated,
                        timestamp: '08 Dec · 16:30',
                      ),
                      CivicTimelineEntry(
                        title: l10n.eventRouted,
                        timestamp: '08 Dec · 16:31',
                      ),
                      CivicTimelineEntry(
                        title: l10n.eventDispatched,
                        timestamp: '09 Dec · 09:10',
                      ),
                      CivicTimelineEntry(
                        title: l10n.statusResolved,
                        current: true,
                        note: l10n.galleryNoteLabel,
                        timestamp: '10 Dec · 11:42',
                      ),
                    ],
                  ),
                ],
              ),
            ),

            // ---- Navigation ---------------------------------------------------
            _Section(
              title: l10n.gallerySectionNavigation,
              child: ClipRect(
                child: CivicBottomNav(
                  items: <CivicNavItem>[
                    CivicNavItem(
                      label: l10n.galleryNavHome,
                      glyph: CivicGlyph.grid,
                    ),
                    CivicNavItem(label: l10n.navReports, glyph: CivicGlyph.list),
                    CivicNavItem(label: l10n.navNearby, glyph: CivicGlyph.map),
                    CivicNavItem(label: l10n.navWards, glyph: CivicGlyph.bell),
                  ],
                  selectedIndex: _navIndex,
                  onSelected: (int index) => setState(() => _navIndex = index),
                  onReport: () =>
                      showCivicSnack(context, message: l10n.reportProblem),
                  reportLabel: l10n.reportProblem,
                ),
              ),
            ),

            // ---- States -------------------------------------------------------
            _Section(
              title: l10n.gallerySectionStates,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: <Widget>[
                  const CivicSkeletonList(count: 2),
                  const SizedBox(height: CivicSpace.m),
                  SizedBox(
                    height: 200,
                    child: CivicEmptyState(
                      title: l10n.myComplaintsEmpty,
                      body: l10n.timelineWaiting,
                    ),
                  ),
                  const SizedBox(height: CivicSpace.m),
                  CivicErrorState(
                    message: l10n.myComplaintsError,
                    retryLabel: l10n.retryLabel,
                    onRetry: () {},
                  ),
                ],
              ),
            ),

            // ---- Instrument details -------------------------------------------
            _Section(
              title: l10n.gallerySectionInstrument,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Row(
                    children: <Widget>[
                      const AccuracyRing(accuracyM: 12),
                      const SizedBox(width: CivicSpace.m),
                      const AccuracyRing(accuracyM: 38),
                      const SizedBox(width: CivicSpace.m),
                      const LiveDot(),
                      const SizedBox(width: CivicSpace.s),
                      const LiveDot(active: false),
                      const SizedBox(width: CivicSpace.m),
                      WardBadge(label: 'W27', highlighted: true),
                    ],
                  ),
                  const SizedBox(height: CivicSpace.m),
                  const CoordinateReadout(
                    latitude: 14.4644,
                    longitude: 75.9218,
                    accuracyM: 12,
                  ),
                  const SizedBox(height: CivicSpace.m),
                  SizedBox(
                    height: 170,
                    child: Stack(
                      children: <Widget>[
                        Positioned.fill(
                          child: DecoratedBox(
                            decoration: BoxDecoration(
                              color: colors.surfaceRaised,
                              borderRadius: CivicRadius.lgAll,
                            ),
                          ),
                        ),
                        const Positioned.fill(child: ViewfinderFrame()),
                        Positioned(
                          left: CivicSpace.xl,
                          bottom: CivicSpace.xl,
                          child: const CoordinateReadout(
                            latitude: 14.4644,
                            longitude: 75.9218,
                            accuracyM: 12,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),

            // ---- Aurora and brand --------------------------------------------
            _Section(
              title: l10n.gallerySectionAurora,
              child: ClipRRect(
                borderRadius: CivicRadius.lgAll,
                child: SizedBox(
                  height: 230,
                  child: AuroraBackground(
                    child: Padding(
                      padding: const EdgeInsets.all(CivicSpace.l),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: <Widget>[
                          Row(
                            children: <Widget>[
                              const CivicBrandMark(size: 42, glow: true),
                              const Spacer(),
                              CivicSignalPill(label: l10n.homeWelcome),
                            ],
                          ),
                          const Spacer(),
                          CivicHeadline(
                            text: l10n.galleryNavHome,
                            accent: l10n.homeTitle,
                          ),
                          const SizedBox(height: CivicSpace.s),
                          const CivicStepDots(count: 3, active: 1),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SwitchRow extends StatelessWidget {
  const _SwitchRow({
    required this.label,
    required this.value,
    required this.onChanged,
  });

  final String label;
  final bool value;
  final ValueChanged<bool> onChanged;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: <Widget>[
        Expanded(
          child: Text(label, style: Theme.of(context).textTheme.bodyMedium),
        ),
        CivicSwitch(
          value: value,
          semanticLabel: label,
          onChanged: onChanged,
        ),
      ],
    );
  }
}

class _Section extends StatelessWidget {
  const _Section({required this.title, required this.child});

  final String title;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Padding(
      padding: const EdgeInsets.only(top: CivicSpace.xxl),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Container(width: 3, height: 14, color: colors.accent),
              const SizedBox(width: CivicSpace.s),
              Text(
                title,
                style: TextStyle(
                  fontFamily: 'CivicSans',
                  fontFamilyFallback: const <String>['CivicSansKn'],
                  fontSize: 13,
                  height: 1.4,
                  letterSpacing: 0.2,
                  fontWeight: FontWeight.w600,
                  color: colors.textSecondary,
                ),
              ),
            ],
          ),
          const SizedBox(height: CivicSpace.m),
          child,
        ],
      ),
    );
  }
}

class _Swatch extends StatelessWidget {
  const _Swatch({required this.name, required this.color});

  final String name;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        Container(
          width: 72,
          height: 48,
          decoration: BoxDecoration(
            color: color,
            borderRadius: CivicRadius.smAll,
            border: Border.all(color: colors.border),
          ),
        ),
        const SizedBox(height: CivicSpace.xs),
        SizedBox(
          width: 72,
          child: Text(
            name,
            style: TextStyle(
              fontFamily: 'CivicMono',
              fontSize: 9,
              height: 1.3,
              color: colors.textSecondary,
            ),
          ),
        ),
      ],
    );
  }
}

class _TypeRow extends StatelessWidget {
  const _TypeRow({required this.name, required this.child});

  final String name;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: CivicSpace.m),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.end,
        children: <Widget>[
          SizedBox(
            width: 80,
            child: Text(
              name,
              style: TextStyle(
                fontFamily: 'CivicMono',
                fontSize: 10,
                height: 1.4,
                color: colors.textSecondary,
              ),
            ),
          ),
          Expanded(child: child),
        ],
      ),
    );
  }
}

class _Thumb extends StatelessWidget {
  const _Thumb({required this.glyph, this.big = false});

  final CivicGlyph glyph;
  final bool big;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return DecoratedBox(
      decoration: BoxDecoration(
        color: colors.surfaceRaised,
        borderRadius: CivicRadius.smAll,
      ),
      child: Center(
        child: CivicIcon(
          glyph,
          size: big ? 46 : 24,
          color: colors.textSecondary,
        ),
      ),
    );
  }
}
