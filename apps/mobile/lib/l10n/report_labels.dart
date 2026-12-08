import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';

/// Localized name of a report category.
String categoryLabel(AppLocalizations l10n, ReportCategory category) {
  return switch (category) {
    ReportCategory.pothole => l10n.categoryPothole,
    ReportCategory.roadDamage => l10n.categoryRoadDamage,
    ReportCategory.garbage => l10n.categoryGarbage,
    ReportCategory.drainage => l10n.categoryDrainage,
    ReportCategory.waterLogging => l10n.categoryWaterLogging,
    ReportCategory.other => l10n.categoryOther,
  };
}

/// Localized name of a category value returned by the API.
String apiCategoryLabel(AppLocalizations l10n, String value) {
  final ReportCategory? category = ReportCategoryApi.fromApiValue(value);
  return category == null ? value : categoryLabel(l10n, category);
}

/// Localized name of a severity band.
String severityLabel(AppLocalizations l10n, String severity) {
  return switch (severity) {
    'low' => l10n.severityLow,
    'medium' => l10n.severityMedium,
    'high' => l10n.severityHigh,
    'critical' => l10n.severityCritical,
    _ => severity,
  };
}
