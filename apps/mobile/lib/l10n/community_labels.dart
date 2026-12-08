import 'package:civic_nexus/core/community/community_models.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';

/// Localized name of a complaint status.
String statusLabel(AppLocalizations l10n, ComplaintState state) {
  return switch (state) {
    ComplaintState.submitted => l10n.statusSubmitted,
    ComplaintState.aiVerified => l10n.statusAiVerified,
    ComplaintState.forwarded => l10n.statusForwarded,
    ComplaintState.dispatched => l10n.statusDispatched,
    ComplaintState.acknowledged => l10n.statusAcknowledged,
    ComplaintState.inProgress => l10n.statusInProgress,
    ComplaintState.resolved => l10n.statusResolved,
    ComplaintState.reopened => l10n.statusReopened,
    ComplaintState.closed => l10n.statusClosed,
    ComplaintState.duplicate => l10n.statusDuplicate,
    ComplaintState.rejected => l10n.statusRejected,
    ComplaintState.unknown => l10n.statusUnknown,
  };
}

/// Localized name of a timeline event, falling back to its status.
String eventLabel(AppLocalizations l10n, TimelineEntry entry) {
  return switch (entry.eventType) {
    'created' => l10n.eventCreated,
    'ai_analyzed' => l10n.eventAiAnalyzed,
    'ai_fallback' => l10n.eventAiFallback,
    'status_changed' => l10n.eventStatusChanged,
    'routed' => l10n.eventRouted,
    'dispatched' => l10n.eventDispatched,
    'duplicate_linked' => l10n.eventDuplicateLinked,
    'photo_added' => l10n.eventPhotoAdded,
    'severity_overridden' => l10n.eventSeverityOverridden,
    _ =>
      entry.toStatus == null ? l10n.eventOther : statusLabel(l10n, entry.toStatus!),
  };
}

/// The sentence a timeline row shows: the event, or the status it moved to.
String eventDetail(AppLocalizations l10n, TimelineEntry entry) {
  if (entry.eventType == 'status_changed' && entry.toStatus != null) {
    return statusLabel(l10n, entry.toStatus!);
  }
  return eventLabel(l10n, entry);
}
