import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

/// Whether OSM tiles are drawn; widget tests turn them off (no network).
final Provider<bool> mapTilesEnabledProvider = Provider<bool>((Ref ref) => true);

/// A map with the pin fixed at the centre: dragging the map moves the point.
class PinMap extends ConsumerWidget {
  const PinMap({
    super.key,
    required this.latitude,
    required this.longitude,
    required this.onMoved,
  });

  /// Point the pin marks.
  final double latitude;

  /// Point the pin marks.
  final double longitude;

  /// Called with the new centre after a drag.
  final void Function(double latitude, double longitude) onMoved;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final ThemeData theme = Theme.of(context);
    final bool tiles = ref.watch(mapTilesEnabledProvider);
    final LatLng centre = LatLng(latitude, longitude);

    return ClipRRect(
      borderRadius: BorderRadius.circular(12),
      child: SizedBox(
        height: 220,
        child: Stack(
          children: <Widget>[
            if (tiles)
              FlutterMap(
                options: MapOptions(
                  initialCenter: centre,
                  initialZoom: 16,
                  interactionOptions: const InteractionOptions(
                    flags: InteractiveFlag.all & ~InteractiveFlag.rotate,
                  ),
                  onPositionChanged: (MapCamera camera, bool hasGesture) {
                    if (hasGesture) {
                      onMoved(camera.center.latitude, camera.center.longitude);
                    }
                  },
                ),
                children: <Widget>[
                  TileLayer(
                    urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
                    userAgentPackageName: 'in.civicnexus.civic_nexus',
                  ),
                ],
              )
            else
              const ColoredBox(
                key: Key('map_placeholder'),
                color: Color(0xFFE8E8E8),
                child: SizedBox.expand(),
              ),
            // The pin tip marks the point: lift the icon by half its height.
            Center(
              child: IgnorePointer(
                child: Transform.translate(
                  offset: const Offset(0, -22),
                  child: Icon(
                    Icons.place,
                    size: 44,
                    color: theme.colorScheme.error,
                  ),
                ),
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
