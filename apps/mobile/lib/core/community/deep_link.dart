import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Route a notification opens: the complaint detail screen.
String complaintPath(int complaintId) => '/complaints/$complaintId';

/// Parse a complaint id out of a deep link.
///
/// Accepts what a push notification actually carries:
///
/// * an app link, `civicnexus://complaint/42`;
/// * a web link, `https://civicnexus.in/complaint/42`;
/// * an in-app path, `/complaints/42`.
///
/// Returns `null` for anything else, so an unknown link opens the app normally
/// instead of landing on an error screen.
int? complaintIdFromLink(String link) {
  final Uri? uri = Uri.tryParse(link.trim());
  if (uri == null) {
    return null;
  }
  final List<String> segments = <String>[
    if (uri.host.isNotEmpty && uri.host != 'civicnexus.in') uri.host,
    ...uri.pathSegments,
  ].where((String part) => part.isNotEmpty).toList();
  if (segments.isEmpty) {
    return null;
  }
  if (segments.first != 'complaint' && segments.first != 'complaints') {
    return null;
  }
  if (segments.length < 2) {
    return null;
  }
  return int.tryParse(segments[1]);
}

/// Parse the data payload of a push notification (FCM `data: {complaint_id: ...}`).
int? complaintIdFromPayload(Map<String, String?> data) {
  final String? raw = data['complaint_id'];
  final int? id = raw == null ? null : int.tryParse(raw);
  if (id != null) {
    return id;
  }
  final String? link = data['link'] ?? data['deeplink'];
  return link == null ? null : complaintIdFromLink(link);
}

/// A deep link waiting to be opened, set by the notification handler.
///
/// The router pushes it and clears it; keeping it in a provider means a tap that
/// arrives before the first frame is not lost.
final StateProvider<String?> pendingDeepLinkProvider = StateProvider<String?>(
  (Ref ref) => null,
);
