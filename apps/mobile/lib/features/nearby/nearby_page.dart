import 'package:civic_nexus/core/community/community_api.dart';
import 'package:civic_nexus/core/community/community_models.dart';
import 'package:civic_nexus/core/location/location_service.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/design/aurora.dart';
import 'package:civic_nexus/design/components/civic_icons.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/components/civic_states.dart';
import 'package:civic_nexus/design/tokens.dart';
import 'package:civic_nexus/features/report/pin_map.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:civic_nexus/l10n/report_labels.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

/// Open problems within a kilometre of the citizen, on a map and as a list.
///
/// Each row offers "I have this problem too", which is the only write this screen
/// does: the API counts it once per citizen and rate limits bursts.
class NearbyPage extends ConsumerStatefulWidget {
  const NearbyPage({super.key});

  @override
  ConsumerState<NearbyPage> createState() => _NearbyPageState();
}

class _NearbyData {
  const _NearbyData({required this.location, required this.issues});

  final DeviceLocation location;
  final List<NearbyIssue> issues;
}

class _NearbyPageState extends ConsumerState<NearbyPage> {
  Future<_NearbyData>? _future;

  @override
  void initState() {
    super.initState();
    _future = _load();
  }

  Future<_NearbyData> _load() async {
    final DeviceLocation location =
        await ref.read(locationServiceProvider).current();
    final List<NearbyIssue> issues = await ref.read(communityApiProvider).nearby(
      latitude: location.latitude,
      longitude: location.longitude,
    );
    return _NearbyData(location: location, issues: issues);
  }

  Future<void> _upvote(NearbyIssue issue) async {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final ScaffoldMessengerState messenger = ScaffoldMessenger.of(context);
    try {
      final UpvoteResult result =
          await ref.read(communityApiProvider).upvote(issue.id);
      messenger.showSnackBar(
        SnackBar(
          content: Text(result.counted ? l10n.meTooDone : l10n.meTooAlready),
        ),
      );
      setState(() {
        _future = _load();
      });
    } on Object catch (error) {
      messenger.showSnackBar(
        SnackBar(content: Text(localizedApiError(l10n, error))),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final CivicColors colors = CivicThemeColors.of(context);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.nearbyTitle)),
      body: AuroraBackground(
        intensity: 0.7,
        child: SafeArea(
          top: false,
          child: FutureBuilder<_NearbyData>(
            future: _future,
            builder:
                (BuildContext context, AsyncSnapshot<_NearbyData> snapshot) {
                  if (snapshot.connectionState != ConnectionState.done) {
                    return const Center(
                      child: Padding(
                        padding: EdgeInsets.all(CivicSpace.xl),
                        child: CivicSkeletonList(),
                      ),
                    );
                  }
                  if (snapshot.hasError) {
                    final Object error = snapshot.error!;
                    final String text = error is LocationFailure
                        ? l10n.nearbyLocationFailed
                        : (error is ApiException
                              ? localizedApiError(l10n, error)
                              : l10n.nearbyFailed);
                    return CivicErrorState(
                      message: text,
                      retryLabel: l10n.retryLabel,
                      onRetry: () => setState(() {
                        _future = _load();
                      }),
                    );
                  }

                  final _NearbyData data = snapshot.data!;
                  return ListView(
                    padding: const EdgeInsets.fromLTRB(
                      CivicSpace.xl,
                      CivicSpace.m,
                      CivicSpace.xl,
                      CivicSpace.xxl,
                    ),
                    children: <Widget>[
                      _NearbyMap(data: data),
                      const SizedBox(height: CivicSpace.m),
                      Row(
                        children: <Widget>[
                          CivicSignalPill(
                            label: l10n.nearbyRadius,
                            color: colors.accentText,
                          ),
                          const Spacer(),
                          Text(
                            '${data.issues.length}',
                            style: TextStyle(
                              fontFamily: 'CivicMono',
                              fontSize: 14,
                              fontWeight: FontWeight.w600,
                              color: colors.textPrimary,
                              fontFeatures: const <FontFeature>[
                                FontFeature.tabularFigures(),
                              ],
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: CivicSpace.m),
                      if (data.issues.isEmpty)
                        SizedBox(
                          height: 220,
                          child: CivicEmptyState(
                            title: l10n.nearbyEmpty,
                            glyph: CivicGlyph.map,
                          ),
                        )
                      else
                        for (final NearbyIssue issue in data.issues) ...<Widget>[
                          Container(
                            key: Key('nearby_${issue.id}'),
                            padding: const EdgeInsets.all(CivicSpace.m),
                            decoration: BoxDecoration(
                              color: colors.surface.withValues(alpha: 0.82),
                              borderRadius: CivicRadius.lgAll,
                              border: Border.all(color: colors.border),
                            ),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: <Widget>[
                                Row(
                                  children: <Widget>[
                                    Container(
                                      width: 42,
                                      height: 42,
                                      decoration: BoxDecoration(
                                        color: colors.accentText.withValues(
                                          alpha: 0.12,
                                        ),
                                        borderRadius: BorderRadius.circular(
                                          CivicRadius.md,
                                        ),
                                      ),
                                      child: Center(
                                        child: CivicIcon(
                                          _glyph(issue.category),
                                          size: 21,
                                          color: colors.accentText,
                                        ),
                                      ),
                                    ),
                                    const SizedBox(width: CivicSpace.m),
                                    Expanded(
                                      child: Column(
                                        crossAxisAlignment:
                                            CrossAxisAlignment.start,
                                        children: <Widget>[
                                          Text(
                                            categoryLabel(
                                              l10n,
                                              issue.category,
                                            ),
                                            style: TextStyle(
                                              fontFamily: 'CivicSans',
                                              fontFamilyFallback:
                                                  const <String>[
                                                    'CivicSansKn',
                                                  ],
                                              fontSize: 15,
                                              height: 1.4,
                                              fontWeight: FontWeight.w600,
                                              color: colors.textPrimary,
                                            ),
                                          ),
                                          const SizedBox(height: 1),
                                          Text(
                                            l10n.affectedCount(
                                              issue.affectedCount,
                                            ),
                                            style: TextStyle(
                                              fontFamily: 'CivicSans',
                                              fontFamilyFallback:
                                                  const <String>[
                                                    'CivicSansKn',
                                                  ],
                                              fontSize: 12,
                                              height: 1.4,
                                              color: colors.textSecondary,
                                            ),
                                          ),
                                        ],
                                      ),
                                    ),
                                  ],
                                ),
                                const SizedBox(height: CivicSpace.xs),
                                Align(
                                  alignment: Alignment.centerRight,
                                  child: TextButton(
                                    key: Key('nearby_upvote_${issue.id}'),
                                    onPressed: () => _upvote(issue),
                                    child: Text(l10n.meTooButton),
                                  ),
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(height: CivicSpace.s),
                        ],
                    ],
                  );
                },
          ),
        ),
      ),
    );
  }

  CivicGlyph _glyph(ReportCategory category) => switch (category) {
    ReportCategory.pothole => CivicGlyph.pothole,
    ReportCategory.roadDamage => CivicGlyph.road,
    ReportCategory.garbage => CivicGlyph.garbage,
    ReportCategory.drainage => CivicGlyph.drainage,
    ReportCategory.waterLogging => CivicGlyph.drainage,
    ReportCategory.other => CivicGlyph.grid,
  };
}

/// The map with one pin per open issue, or a placeholder when tiles are off.
class _NearbyMap extends ConsumerWidget {
  const _NearbyMap({required this.data});

  final _NearbyData data;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final bool tiles = ref.watch(mapTilesEnabledProvider);
    final CivicColors colors = CivicThemeColors.of(context);
    final LatLng centre = LatLng(data.location.latitude, data.location.longitude);

    return Container(
      decoration: BoxDecoration(
        borderRadius: CivicRadius.lgAll,
        border: Border.all(color: colors.border),
      ),
      child: ClipRRect(
        borderRadius: CivicRadius.lgAll,
        child: SizedBox(
          height: 220,
          child: Stack(
            children: <Widget>[
              if (tiles)
                FlutterMap(
                  options: MapOptions(
                    initialCenter: centre,
                    initialZoom: 15,
                    interactionOptions: const InteractionOptions(
                      flags: InteractiveFlag.all & ~InteractiveFlag.rotate,
                    ),
                  ),
                  children: <Widget>[
                    TileLayer(
                      urlTemplate:
                          'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
                      userAgentPackageName: 'in.civicnexus.civic_nexus',
                    ),
                    MarkerLayer(
                      markers: <Marker>[
                        for (final NearbyIssue issue in data.issues)
                          Marker(
                            point: LatLng(issue.latitude, issue.longitude),
                            width: 36,
                            height: 36,
                            child: Icon(
                              Icons.place,
                              color: colors.severityCritical,
                              size: 32,
                            ),
                          ),
                      ],
                    ),
                  ],
                )
              else
                ColoredBox(
                  key: const Key('nearby_map_placeholder'),
                  color: colors.surfaceRaised,
                  child: const SizedBox.expand(),
                ),
              Center(
                child: Container(
                  width: 46,
                  height: 46,
                  decoration: BoxDecoration(
                    color: colors.accent.withValues(alpha: 0.35),
                    shape: BoxShape.circle,
                    border: Border.all(
                      color: colors.accentText.withValues(alpha: 0.6),
                    ),
                  ),
                  child: Center(
                    child: CivicIcon(
                      CivicGlyph.pin,
                      size: 20,
                      color: colors.textPrimary,
                    ),
                  ),
                ),
              ),
              Positioned(
                right: CivicSpace.s,
                bottom: CivicSpace.xs,
                child: Text(
                  '© OpenStreetMap',
                  style: TextStyle(
                    fontFamily: 'CivicMono',
                    fontSize: 9,
                    color: colors.textSecondary,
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
