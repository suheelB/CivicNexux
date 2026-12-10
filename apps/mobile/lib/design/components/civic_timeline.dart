import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/motion.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:flutter/widgets.dart';

/// One step on the complaint timeline. The app never invents steps: each entry
/// mirrors an audit event from the API.
class CivicTimelineEntry {
  const CivicTimelineEntry({
    required this.title,
    this.detail,
    this.note,
    this.timestamp,
    this.tone,
    this.current = false,
  });

  /// Localised event name.
  final String title;

  /// Optional localised status or reason line.
  final String? detail;

  /// Officer's reason or note, already localised or quoted verbatim.
  final String? note;

  /// Localised date or date + time.
  final String? timestamp;

  /// Defaults to the secondary text colour.
  final Color? tone;

  /// The latest step: gets a filled node and a hairline accent ring.
  final bool current;
}

/// Vertical audit track: nodes, connecting line, and the newest step marked.
class CivicTimeline extends StatelessWidget {
  const CivicTimeline({super.key, required this.entries});

  final List<CivicTimelineEntry> entries;

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        for (int i = 0; i < entries.length; i++)
          _Row(
            entry: entries[i],
            first: i == 0,
            last: i == entries.length - 1,
            colors: colors,
          ),
      ],
    );
  }
}

class _Row extends StatelessWidget {
  const _Row({
    required this.entry,
    required this.first,
    required this.last,
    required this.colors,
  });

  final CivicTimelineEntry entry;
  final bool first;
  final bool last;
  final CivicColors colors;

  @override
  Widget build(BuildContext context) {
    final Color tone = entry.tone ??
        (entry.current ? colors.accentText : colors.textSecondary);
    return IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          SizedBox(
            width: 22,
            child: Column(
              children: <Widget>[
                Container(
                  width: 2,
                  height: 6,
                  color: first ? const Color(0x00000000) : colors.border,
                ),
                Container(
                  width: entry.current ? 11 : 8,
                  height: entry.current ? 11 : 8,
                  decoration: BoxDecoration(
                    color: entry.current ? colors.accent : colors.surface,
                    shape: BoxShape.circle,
                    border: Border.all(
                      color: entry.current ? colors.accent : colors.border,
                      width: 1.5,
                    ),
                  ),
                ),
                Expanded(
                  child: Container(
                    width: 2,
                    color: last ? const Color(0x00000000) : colors.border,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: CivicSpace.m),
          Expanded(
            child: Padding(
              padding: EdgeInsets.only(bottom: last ? 0 : CivicSpace.l),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    entry.title,
                    style: TextStyle(
                      fontFamily: 'CivicSans',
                      fontFamilyFallback: const <String>['CivicSansKn'],
                      fontSize: 15,
                      height: 1.45,
                      fontWeight:
                          entry.current ? FontWeight.w600 : FontWeight.w500,
                      color: entry.current ? colors.textPrimary : colors.textPrimary,
                    ),
                  ),
                  if (entry.detail != null) ...<Widget>[
                    const SizedBox(height: 1),
                    Text(
                      entry.detail!,
                      style: TextStyle(
                        fontFamily: 'CivicSans',
                        fontFamilyFallback: const <String>['CivicSansKn'],
                        fontSize: 13,
                        height: 1.45,
                        color: tone,
                      ),
                    ),
                  ],
                  if (entry.note != null && entry.note!.trim().isNotEmpty) ...<Widget>[
                    const SizedBox(height: CivicSpace.xs + 2),
                    CivicPanel(
                      padding: const EdgeInsets.symmetric(
                        horizontal: CivicSpace.m,
                        vertical: CivicSpace.s,
                      ),
                      child: Text(
                        entry.note!,
                        style: TextStyle(
                          fontFamily: 'CivicSans',
                          fontFamilyFallback: const <String>['CivicSansKn'],
                          fontSize: 13,
                          height: 1.5,
                          fontStyle: FontStyle.italic,
                          color: colors.textSecondary,
                        ),
                      ),
                    ),
                  ],
                  if (entry.timestamp != null) ...<Widget>[
                    const SizedBox(height: CivicSpace.xs),
                    Text(
                      entry.timestamp!,
                      style: TextStyle(
                        fontFamily: 'CivicMono',
                        fontSize: 11,
                        height: 1.4,
                        letterSpacing: 0.3,
                        color: colors.textSecondary,
                        fontFeatures: const <FontFeature>[
                          FontFeature.tabularFigures(),
                        ],
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Before/after comparison: drag the handle to reveal the fix.
///
/// Both sides are supplied as widgets so the caller controls image loading,
/// caching and placeholders; this widget only owns the split.
class CivicBeforeAfterSlider extends StatefulWidget {
  const CivicBeforeAfterSlider({
    super.key,
    required this.before,
    required this.after,
    required this.beforeLabel,
    required this.afterLabel,
    this.height = 220,
    this.semanticLabel,
  });

  final Widget before;
  final Widget after;

  /// Localised labels, drawn in mono caps at the edges.
  final String beforeLabel;
  final String afterLabel;
  final double height;
  final String? semanticLabel;

  @override
  State<CivicBeforeAfterSlider> createState() => _CivicBeforeAfterSliderState();
}

class _CivicBeforeAfterSliderState extends State<CivicBeforeAfterSlider> {
  double _split = 0.5;

  void _update(Offset localPosition, double width) {
    setState(() {
      _split = (localPosition.dx / width).clamp(0.05, 0.95);
    });
  }

  @override
  Widget build(BuildContext context) {
    final CivicColors colors = CivicThemeColors.of(context);
    return Semantics(
      label: widget.semanticLabel,
      slider: true,
      value: '${(_split * 100).round()}%',
      child: LayoutBuilder(
        builder: (BuildContext context, BoxConstraints constraints) {
          return GestureDetector(
            onHorizontalDragUpdate: (DragUpdateDetails details) =>
                _update(details.localPosition, constraints.maxWidth),
            onTapDown: (TapDownDetails details) =>
                _update(details.localPosition, constraints.maxWidth),
            child: SizedBox(
              height: widget.height,
              child: ClipRRect(
                borderRadius: CivicRadius.mdAll,
                child: Stack(
                  fit: StackFit.expand,
                  children: <Widget>[
                    widget.before,
                    ClipRect(
                      clipper: _RightClipper(_split),
                      child: widget.after,
                    ),
                    Positioned(
                      left: constraints.maxWidth * _split - 1,
                      top: 0,
                      bottom: 0,
                      child: Container(
                        width: 2,
                        color: colors.accent,
                      ),
                    ),
                    Positioned(
                      left: constraints.maxWidth * _split - 18,
                      top: widget.height / 2 - 18,
                      child: Container(
                        width: 36,
                        height: 36,
                        decoration: BoxDecoration(
                          color: colors.surface,
                          shape: BoxShape.circle,
                          border: Border.all(color: colors.accent, width: 1.5),
                        ),
                        child: Center(
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: <Widget>[
                              Container(
                                width: 2,
                                height: 12,
                                color: colors.textSecondary,
                              ),
                              const SizedBox(width: 3),
                              Container(
                                width: 2,
                                height: 12,
                                color: colors.textSecondary,
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                    Positioned(
                      left: CivicSpace.s,
                      top: CivicSpace.s,
                      child: _Tag(label: widget.beforeLabel, colors: colors),
                    ),
                    Positioned(
                      right: CivicSpace.s,
                      top: CivicSpace.s,
                      child: _Tag(label: widget.afterLabel, colors: colors),
                    ),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
  }
}

class _RightClipper extends CustomClipper<Rect> {
  _RightClipper(this.split);

  final double split;

  @override
  Rect getClip(Size size) =>
      Rect.fromLTRB(size.width * split, 0, size.width, size.height);

  @override
  bool shouldReclip(_RightClipper oldClipper) => oldClipper.split != split;
}

class _Tag extends StatelessWidget {
  const _Tag({required this.label, required this.colors});

  final String label;
  final CivicColors colors;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(
        horizontal: CivicSpace.s,
        vertical: CivicSpace.xxs + 1,
      ),
      decoration: BoxDecoration(
        color: colors.scrim,
        borderRadius: CivicRadius.smAll,
      ),
      child: Text(
        label.toUpperCase(),
        style: const TextStyle(
          fontFamily: 'CivicMono',
          fontSize: 10,
          height: 1.4,
          letterSpacing: 1,
          fontWeight: FontWeight.w500,
          // The scrim is dark in both themes, so the label is always light.
          color: Color(0xFFF2F5F7),
        ),
      ),
    );
  }
}

/// Fade a timeline in once when it is first shown, honouring reduce motion.
class CivicTimelineReveal extends StatelessWidget {
  const CivicTimelineReveal({
    super.key,
    required this.animation,
    required this.child,
  });

  final Animation<double> animation;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return CivicAnim.riseFade(
      context: context,
      animation: animation,
      child: child,
    );
  }
}
