# Civic Instrument — the Civic Nexus design system

Civic Nexus should read as a piece of city infrastructure a resident trusts, not
as an app someone generated. The direction is **Civic Instrument**: a calm
mission-control aesthetic — precise, data-aware, instrument-like — warmed by
Davanagere's own identity (Kannada first, ward grid, local names). Not neon
cyberpunk, not a purple gradient hero, not a toy.

This document is the reference for the tokens in
`apps/mobile/lib/design/tokens.dart`, the theme in `design/theme.dart`, the
components in `design/components/`, and the review gallery at `/dev/gallery`.

---

## 1. Principles

1. **One accent, used sparingly.** Signal-lime marks the single primary action and
   live status. Everything else is ink, paper, hairline borders and tonal steps.
2. **Information, not decoration.** Every technical detail — coordinate readout,
   GPS accuracy ring, ward badge, viewfinder ticks — carries a value the citizen
   or officer needs. Nothing is ornament.
3. **The data leads.** Type hierarchy is built around what the citizen reads in
   the sun: the ID, the ward, the status, the deadline.
4. **Colour is never the only signal.** Severity has four shapes; status has a
   rail position and a word.
5. **Two first-class themes.** Ink-navy night and daylight paper are designed
   together; neither is an inversion of the other.
6. **Motion explains change.** One ambient animation maximum; the OS
   "remove animations" setting and the in-app switch both stop motion.
7. **Cheap by default.** Blur appears in two places only (bottom nav, sheets) and
   is replaced by opaque surfaces when *lite effects* is on.

---

## 2. Colour

Roles live in `CivicColors` (`dark`, `light`). Components read roles, never raw
hex values.

### 2.1 Roles

| Role | Dark (ink-navy) | Light (daylight) | Used for |
| --- | --- | --- | --- |
| `bg` | `#070A10` | `#F2F4EF` | App background |
| `surface` | `#0C1119` | `#FFFFFF` | Flat panels, cards, nav |
| `surface-raised` | `#121A25` | `#FFFFFF` | Sheets, dialogs, raised cards |
| `border` | `#26333F` | `#D3DAE0` | 1px hairlines |
| `text-primary` | `#ECF1F6` | `#0B1220` | Body, headings |
| `text-secondary` | `#A2B0C0` | `#4A5A6C` | Captions, meta, inactive |
| `accent` | `#C8F24E` | `#B6E24A` | Primary fill, live status |
| `accent-on` | `#0A0F14` | `#0B1220` | Text on accent fill |
| `accent-text` | `#C8F24E` | `#4A6B00` | Accent as text on `bg` |
| `success` | `#57E2A6` | `#0E7A4D` | Resolved |
| `warning` | `#F2C14E` | `#7A5200` | Waiting, SLA near breach |
| `danger` | `#FF7A7A` | `#B42318` | Breach, destructive, errors |
| `severity-1` low | `#6BC8F2` | `#0A6091` | Low severity |
| `severity-2` medium | `#F2C14E` | `#7A5200` | Medium severity |
| `severity-3` high | `#FFA24D` | `#9C4308` | High severity |
| `severity-4` critical | `#FF6278` | `#AE0F23` | Critical severity |
| `glow` | lime @ 35% | lime @ 20% | The single glow, primary action |

Severity shapes (never colour alone): low = circle, medium = diamond,
high = triangle, critical = bar.

### 2.2 Contrast (WCAG 2.1, measured)

Asserted by `test/design/contrast_test.dart`, which prints this table.

| Pair | Dark | Light | Minimum |
| --- | --- | --- | --- |
| text-primary on bg | 17.43:1 | 16.91:1 | 7.0 (AAA) |
| text-primary on surface | 16.65:1 | 18.72:1 | 7.0 (AAA) |
| text-secondary on bg | 8.97:1 | 6.38:1 | 4.5 (AA) |
| text-secondary on surface | 8.57:1 | 7.07:1 | 4.5 (AA) |
| accent-text on bg | 15.35:1 | 5.59:1 | 4.5 (AA) |
| accent-on on accent | 14.91:1 | 12.45:1 | 7.0 (AAA) |
| success on surface | 11.56:1 | 5.37:1 | 4.5 |
| warning on surface | 11.27:1 | 6.92:1 | 4.5 |
| danger on surface | 7.49:1 | 6.57:1 | 4.5 |
| severity-1 on surface | 10.06:1 | 6.79:1 | 3.0 (graphic) |
| severity-2 on surface | 11.27:1 | 6.92:1 | 3.0 |
| severity-3 on surface | 9.49:1 | 6.52:1 | 3.0 |
| severity-4 on surface | 6.55:1 | 7.26:1 | 3.0 |

The daylight theme clears AAA for primary text, so the app stays readable in
direct sunlight.

---

## 3. Typography

- **UI:** Noto Sans (bundled, `CivicSans`) with Noto Sans Kannada as the primary
  fallback (`CivicSansKn`). Both are bundled under `assets/fonts`; nothing is
  fetched at runtime.
- **Data:** JetBrains Mono (`CivicMono`), always with tabular figures, for IDs,
  coordinates and scores.

Line-heights carry roughly 12% more leading than a Latin-only scale because
Kannada needs it: `display 1.24`, `title 1.30`, `body 1.52`, `label 1.45`,
`caption 1.50`, `mono 1.45`.

| Step | Size | Weight | Use |
| --- | --- | --- | --- |
| display | 34 | 600 | Complaint IDs, splash, gallery title |
| title | 24 | 600 | Screen titles, sheet titles |
| body | 16 | 400 | Sentences, descriptions |
| label | 14 | 500/600 | Field labels, status, buttons |
| caption | 12 | 400 | Meta, timestamps |
| mono | 13 | 500 | IDs, coordinates, scores (tabular) |

---

## 4. Space, radius, elevation

- **Spacing:** 4pt grid — 2, 4, 8, 12, 16, 24, 32, 48. Density varies on purpose:
  complaint rows are tight (12), hero actions and empty states are generous (24–48).
- **Radius:** 8 (badges, thumbnails), 14 (panels, cards, tiles), 22 (sheets,
  viewfinder), full (buttons, pills, switches).
- **Elevation:** borders and tonal steps first. A single soft shadow exists for
  panels and is never stacked. The top edge of every panel carries a 1px inner
  highlight (≈4.5% of `text-primary`) instead of a drop shadow.
- **Touch:** 48dp minimum; buttons are 52–56dp tall, list rows 48dp.

---

## 5. Motion

| Token | Value | Use |
| --- | --- | --- |
| `fast` | 120 ms | Press-down, colour states |
| `base` | 220 ms | Toggles, indicator slides, label morphs |
| `slow` | 380 ms | Severity fill, reveals |
| `intro` | 1200 ms | Splash, the one-time button sweep |

Easings: `standard` (0.2, 0, 0, 1) for state changes, `emphasised`
(0.05, 0.7, 0.1, 1) for entrances, spring physics for direct manipulation
(button release, toggle thumb).

Rules:

- Max one ambient animation per screen (live GPS ring, skeleton pulse).
- `CivicMotionScope` collapses every duration to zero when the OS asks for
  reduced motion or the in-app switch is on.
- Glow is allowed on exactly one element per screen: the primary action or a
  live-status element.
- Haptics: light tick for selections and toggles, medium for submit, heavy for
  failures.

---

## 6. Components

All live in `apps/mobile/lib/design/components/`. Every one is custom-painted;
no stock Material control appears in the interface.

| Component | File | Spec |
| --- | --- | --- |
| `CivicButton` | `civic_button.dart` | 4 variants (primary/secondary/tertiary/destructive), 52–56dp, 3% press compress with spring release, light haptic, one edge-light sweep on first appearance (primary, once), label morphs to a 2.2px progress ring while loading. Disabled state exposes `disabledReason` to semantics and a tooltip. |
| `CivicLanguageToggle` | `civic_toggles.dart` | 156×48dp segmented control, both labels always visible, active label bold, thumb slides on a spring. |
| `CivicThemeToggle` | `civic_toggles.dart` | 48dp circle, sun/moon morph with a slight rotation. Cycles system → night → day. |
| `CivicSwitch` | `civic_toggles.dart` | 54×30dp custom switch inside a 48dp target; spring thumb; 1.5px accent border + 6px glow when on. |
| `CivicCategoryTile` | `civic_category_tile.dart` | 138dp floor (grows with font scale), 34px line glyph, active-language label plus the other language at the same 15px size, accent hairline + check corner when selected. |
| `CivicSeverityMeter` / `CivicSeverityChip` | `civic_severity.dart` | Four segments with distinct marker shapes, staggered fill animation on arrival, mono score `/100`, level name in the semantic colour. |
| `CivicComplaintCard` | `civic_complaint_card.dart` | 3px status rail, mono ID, ward badge, 56dp thumbnail, SLA row + 3px progress bar that turns to danger at 80%, swipe right to upvote / left to reopen (row never disappears). |
| `CivicTimeline` | `civic_timeline.dart` | Vertical track, 8px nodes, 11px accent node for the current step, optional note panel, mono timestamp. |
| `CivicBeforeAfterSlider` | `civic_timeline.dart` | Draggable split (5–95%), 36dp handle, mono BEFORE/AFTER tags. |
| `CivicBottomNav` | `civic_bottom_nav.dart` | Floating glass bar, 64dp, sliding indicator, raised 60dp centre Report action (the one glow on the screen), opaque when lite effects are on. |
| `showCivicSheet` / `showCivicDialog` / `showCivicSnack` | `civic_feedback.dart` | Sheet with drag handle and blurred backdrop; dialog reserved for destructive confirmation; snackbar with tone glyph and one action. |
| `CivicSkeleton`, `CivicSkeletonList`, `CivicEmptyState`, `CivicErrorState` | `civic_states.dart` | Skeleton pulse (static under reduce motion), empty state with ward motif, error state with one retry action. |
| `CivicPanel`, `WardBadge`, `CoordinateReadout`, `AccuracyRing`, `ViewfinderFrame`, `LiveDot` | `civic_panel.dart` | Surfaces, ward identity, tabular GPS readout, live accuracy ring, corner ticks, live dot. |
| `CivicIcon` + `SeverityMarker` | `civic_icons.dart` | One hand-drawn glyph set (18 glyphs), 1.75px stroke, 24×24 box. |

### Gallery

`/dev/gallery` (debug builds only, also linked from Settings → Design gallery)
renders every component against the live theme, language and motion settings.
Use it to review a change before touching a product screen.

---

## 7. Do / Don't

**Do**

- Use `CivicThemeColors.of(context)` and the tokens; never a raw hex in a widget.
- Put the primary action in the bottom 40% of the screen.
- Let empty space be empty; a hero area earns its space with the report action.
- Pair every severity colour with its shape and label.
- Write the sentence a neighbour would say, in both languages.

**Don't**

- Don't add a second glow, gradient text, blobs or a grid of identical cards.
- Don't use colour alone for status or severity.
- Don't animate an idle screen; no permanent pulse.
- Don't stack shadows, use blur outside the nav and sheets, or add a third
  font family.
- Don't mix stock Material icons into a screen that uses `CivicIcon`.

### Anti-generic checklist

- [x] No purple/blue gradient hero, blobs or gradient text
- [x] No stock Material interactive control; every control is custom-painted
- [x] Clear left-aligned hierarchy rather than centred everything
- [x] One glowing element per screen
- [x] One custom icon family, no mixed packs or emoji
- [x] Deliberate density contrast (tight rows, generous heroes)
- [x] Copy in both languages; no filler strings in components
- [x] Davanagere identity: ward motif, Kannada-first type, ward badges, local copy
- [x] Daylight theme passes AAA for primary text
- [x] Primary actions sit in the bottom 40%

---

## 8. Accessibility & localisation

- Dynamic type to 200%: tiles and cards use minimum heights, not fixed heights;
  text wraps and truncates with ellipsis rather than clipping.
- Screen-reader labels in both languages: components expose semantics labels,
  roles (`button`, `selected`, `toggled`, `slider`) and hints.
- 48dp minimum targets on every control, including the language toggle halves
  and the switch.
- No colour-only meaning; reduced-motion support; layouts are direction-agnostic
  (start/end only, no hard left/right assumptions).
- Every string comes from `app_en.arb` / `app_kn.arb`. Kannada strings awaiting a
  native reviewer are listed in `apps/mobile/lib/l10n/TODO-kn-review.md`.

---

## 9. Before / after (this chunk)

| Area | Before | After |
| --- | --- | --- |
| Theme | A single seeded Material 3 teal, default brightness only | Two designed palettes with manual system/night/day switch, roles in one file |
| Colour | Material `ColorScheme` roles | Civic roles incl. severity ramp + accent that passes contrast in both themes |
| Type | Material default (Roboto), one locale-flat scale | Bundled Noto Sans + Noto Sans Kannada fallback + JetBrains Mono, 6-step scale with Kannada leading |
| Icons | Stock Material icons per screen | 19 hand-drawn glyphs at one stroke weight |
| Controls | `FilledButton`, stock switch, chips | Custom button, language/theme toggles, switch, category tiles, severity meter, complaint card, timeline, before/after slider, floating nav |
| States | Material `CircularProgressIndicator` and text | Skeleton, empty (ward motif) and error components |
| Motion | Defaults | Tokenised durations and springs, reduce-motion and lite-effects switches |
| Review | None | `/dev/gallery` + contrast test + component tests + goldens |

### Logic touched

No business logic changed. Touched surfaces, all presentation or wiring:

- `lib/app.dart`: theme/darkTheme/themeMode plus the motion and effects scopes.
- `lib/core/router/app_router.dart`: one debug-only `/dev/gallery` route.
- `lib/features/settings/settings_page.dart`: one debug-only gallery link.
- `pubspec.yaml`: bundled fonts and asset folder.
- `lib/l10n/*.arb`: 24 gallery/review strings (English + Kannada, flagged for
  native review).
- `lib/core/theme/app_theme.dart` was replaced by `lib/design/theme.dart` and
  deleted; nothing imports the old file.

Routes, providers, API calls and tests for existing behaviour are untouched; the
full suite still passes.

---

## 10. Known gaps

- Golden files were generated on Windows. Flutter text rasterisation can differ
  by a few pixels on the Linux CI runner, so goldens are not yet wired into CI.
- `lite effects` is a manual switch; it does not yet auto-detect low-RAM devices
  (would need `device_info_plus` or a platform channel).
- Haptics respect the app's own calls but Android has no public API to read the
  system haptic setting, so "respect the OS haptic setting" is not verifiable
  from Flutter.
- The splash wordmark draw-in and the ward-map texture on splash are specified
  here but the splash screen itself is not redesigned yet (next chunk).
- Kannada strings added for the gallery are flagged for native review.

---

## 11. Midnight-aurora refresh (chunk 11, screens)

The system moved from an instrument-like lime night to a warmer, more futuristic
"midnight aurora": a deep plum sky with one electric-violet action and soft coral
and mint light. The structure, components and accessibility rules are unchanged;
the palette, type scale and every screen are rebuilt on it.

### Palette

| Role | Night | Daylight | Notes |
| --- | --- | --- | --- |
| Background | `#08070E` | `#F4F2FC` | Deep plum night; lilac paper |
| Surface / raised | `#121020` / `#1A1729` | `#FFFFFF` / `#FDFCFF` | Panels use a hairline and a top sheen, no shadow stack |
| Accent action | `#4F2FC9` | `#4B2EBF` | Electric violet; white ink |
| Accent light (text, orbit) | `#C3B1FF` | `#4B2EBF` | Headline second line, live signals |
| Success / warning / danger | `#6FE9C2` / `#FFC96B` / `#FF8E9E` | `#0B7A57` / `#7A5200` / `#B4232E` | Status and severity |

Measured contrast (asserted by `test/design/contrast_test.dart`):

| Pair | Night | Daylight |
| --- | --- | --- |
| Primary text on background | 18.3:1 | 16.9:1 |
| Primary text on surface | 17.1:1 | 18.7:1 |
| Secondary text on surface | 8.7:1 | 7.6:1 |
| Accent text on background | 10.6:1 | 7.8:1 |
| Ink on accent fill | 7.4:1 | 8.6:1 |
| Severity low / medium / high / critical on surface | 11.2 / 12.3 / 9.4 / 7.1:1 | 6.8 / 6.9 / 6.5 / 7.2:1 |

The accent fill is deliberately deeper than the reference lavender: a bright
`#A78BFA` fill cannot reach 7:1 with dark or light ink, so the fill carries white
ink and the bright violet survives as *light* (`accentText`), glow and orbit.

### Type and shape

- Display is now 40px at 700 weight with -1.0 tracking; the second headline line
  is the accent light colour. Kannada drops tracking and gets 1.3 leading.
- Body 16/1.55, title 26/1.22, labels 14, captions 12, mono 13 tabular.
- Radii: 8, 14, 22, full. Hero cards and the floating nav use 22; actions stay
  full pills.
- Inputs are soft filled wells; stock Filled/Outlined/Text buttons inherit the
  violet pill so a mixed screen never shows two action languages.

### Signature layer (`lib/design/aurora.dart`)

- `AuroraBackground`: three radial light fields, an orbit ring and signal dots.
  It is the only decoration, always behind content; lite effects keep one field
  and drop the orbit.
- `CivicBrandMark`: orbit crossing a 3x3 ward grid, drawn from the palette.
- `CivicHeadline`, `CivicSignalPill`, `CivicStepDots`, `CivicBackButton`.
- Gallery shows the layer in a new "Aurora and brand" section at the end.

### Screens

All screens rebuilt on the system, no logic or route changes: splash, language,
consent, login, OTP, home, report (category, capture, confirm, sent), my
complaints, complaint detail, nearby, wards, updates and settings.

- Splash: brand mark with glow, app name at 42px, progress dots.
- Language: native script at 28px, gradient card for the active choice.
- Consent: notice as quiet panels; the tick now sits pinned above the action.
- Login/OTP: mono phone field, 30px spaced code field, pill action.
- Home: signal pill, two-line headline, glowing report card, four tools, three
  categories.
- Report: step dots in the header; grid uses a fixed 168dp row height so the last
  row stays reachable on short screens; framed viewfinder with a shutter ring.
- Tracking: gradient status hero, mono complaint IDs, audit timeline in a panel.
- Settings: account first (so deletion stays findable), appearance with theme
  morph, reduce motion and lite effects, language, about.

### Checks

- `flutter analyze`: clean.
- `flutter test`: 78 passed (components, contrast, goldens, onboarding, report,
  community).
- Goldens regenerated for the new palette and typography (Windows, as before).
- Device pass on the Android phone over USB at 100% and 200% text, in English
  and Kannada: home, nearby, complaint cards, complaint detail, report category,
  settings and the gallery. No RenderFlex overflow remained after the fixes.
- At 200% the display headline is capped at 140% so words do not break; body
  text follows the full system scale. Tool and category grids switch to two
  columns / full-width rows, and the report card grows instead of clipping.
- CI goldens remain open.

### Known gaps after this pass

- The aurora is static; a slow drift was left out to keep lite effects and the
  reduce-motion path simple.
- The report confirm map still uses the existing `PinMap` styling.
- Kannada review of the new gallery section name is pending.
