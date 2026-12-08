import 'package:civic_nexus/core/community/community_api.dart';
import 'package:civic_nexus/core/community/community_models.dart';
import 'package:civic_nexus/core/location/location_service.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/core/reports/report_models.dart';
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
    final DeviceLocation location = await ref.read(locationServiceProvider).current();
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
      final UpvoteResult result = await ref.read(communityApiProvider).upvote(issue.id);
      messenger.showSnackBar(
        SnackBar(content: Text(result.counted ? l10n.meTooDone : l10n.meTooAlready)),
      );
      setState(() {
        _future = _load();
      });
    } on Object catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(localizedApiError(l10n, error))));
    }
  }

  @override
  Widget build(BuildContext context) {
    final AppLocalizations l10n = AppLocalizations.of(context);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.nearbyTitle)),
      body: SafeArea(
        child: FutureBuilder<_NearbyData>(
          future: _future,
          builder: (BuildContext context, AsyncSnapshot<_NearbyData> snapshot) {
            if (snapshot.connectionState != ConnectionState.done) {
              return const Center(child: CircularProgressIndicator());
            }
            if (snapshot.hasError) {
              final Object error = snapshot.error!;
              final String text = error is LocationFailure
                  ? l10n.nearbyLocationFailed
                  : (error is ApiException
                        ? localizedApiError(l10n, error)
                        : l10n.nearbyFailed);
              return Center(
                child: Padding(
                  padding: const EdgeInsets.all(24),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: <Widget>[
                      Text(text, textAlign: TextAlign.center),
                      const SizedBox(height: 16),
                      OutlinedButton(
                        key: const Key('nearby_retry'),
                        onPressed: () => setState(() {
                          _future = _load();
                        }),
                        child: Text(l10n.retryLabel),
                      ),
                    ],
                  ),
                ),
              );
            }

            final _NearbyData data = snapshot.data!;
            return ListView(
              padding: const EdgeInsets.all(16),
              children: <Widget>[
                _NearbyMap(data: data),
                const SizedBox(height: 8),
                Chip(avatar: const Icon(Icons.radar, size: 18), label: Text(l10n.nearbyRadius)),
                const SizedBox(height: 8),
                if (data.issues.isEmpty)
                  Padding(
                    padding: const EdgeInsets.all(24),
                    child: Text(l10n.nearbyEmpty, textAlign: TextAlign.center),
                  )
                else
                  for (final NearbyIssue issue in data.issues)
                    Card(
                      key: Key('nearby_${issue.id}'),
                      child: ListTile(
                        title: Text(categoryLabel(l10n, issue.category)),
                        subtitle: Text(l10n.affectedCount(issue.affectedCount)),
                        trailing: TextButton(
                          key: Key('nearby_upvote_${issue.id}'),
                          onPressed: () => _upvote(issue),
                          child: Text(l10n.meTooButton),
                        ),
                      ),
                    ),
              ],
            );
          },
        ),
      ),
    );
  }
}

/// The map with one pin per open issue, or a placeholder when tiles are off.
class _NearbyMap extends ConsumerWidget {
  const _NearbyMap({required this.data});

  final _NearbyData data;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final bool tiles = ref.watch(mapTilesEnabledProvider);
    final ThemeData theme = Theme.of(context);
    final LatLng centre = LatLng(data.location.latitude, data.location.longitude);

    return ClipRRect(
      borderRadius: BorderRadius.circular(12),
      child: SizedBox(
        height: 240,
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
                    urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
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
                            color: theme.colorScheme.error,
                            size: 32,
                          ),
                        ),
                    ],
                  ),
                ],
              )
            else
              const ColoredBox(
                key: Key('nearby_map_placeholder'),
                color: Color(0xFFE8E8E8),
                child: SizedBox.expand(),
              ),
            Center(
              child: IgnorePointer(
                child: Icon(Icons.my_location, color: theme.colorScheme.primary, size: 24),
              ),
            ),
            Positioned(
              right: 4,
              bottom: 2,
              child: Text(
                '© OpenStreetMap',
                style: theme.textTheme.labelSmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
