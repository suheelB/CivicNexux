import 'package:civic_nexus/core/onboarding/onboarding_controller.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// DPDP Act consent screen: what is collected, why, and how to delete it.
///
/// The accept button stays disabled until the checkbox is ticked, and the
/// acceptance is recorded locally for the exact consent version the API expects.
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
    final ThemeData theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.consentTitle)),
      body: SafeArea(
        child: Column(
          children: <Widget>[
            Expanded(
              child: ListView(
                padding: const EdgeInsets.all(24),
                children: <Widget>[
                  Text(
                    l10n.consentIntro,
                    style: theme.textTheme.bodyLarge,
                  ),
                  const SizedBox(height: 20),
                  _ConsentPoint(icon: Icons.place_outlined, text: l10n.consentPointLocation),
                  _ConsentPoint(icon: Icons.photo_camera_outlined, text: l10n.consentPointPhotos),
                  _ConsentPoint(icon: Icons.lock_outline, text: l10n.consentPointPhone),
                  _ConsentPoint(icon: Icons.delete_outline, text: l10n.consentPointDelete),
                  const SizedBox(height: 12),
                  CheckboxListTile(
                    key: const Key('consent_checkbox'),
                    value: _accepted,
                    onChanged: (bool? value) =>
                        setState(() => _accepted = value ?? false),
                    controlAffinity: ListTileControlAffinity.leading,
                    contentPadding: EdgeInsets.zero,
                    title: Text(l10n.consentCheckbox),
                  ),
                ],
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(24),
              child: SizedBox(
                width: double.infinity,
                height: 56,
                child: FilledButton(
                  key: const Key('consent_accept'),
                  onPressed: _accepted
                      ? () => ref
                            .read(onboardingControllerProvider.notifier)
                            .acceptConsent()
                      : null,
                  child: Text(l10n.consentAccept),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// One plain-language point with a large icon, readable by low-literacy users.
class _ConsentPoint extends StatelessWidget {
  const _ConsentPoint({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    final ThemeData theme = Theme.of(context);

    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Icon(icon, size: 28, color: theme.colorScheme.primary),
          const SizedBox(width: 12),
          Expanded(
            child: Text(text, style: theme.textTheme.bodyMedium),
          ),
        ],
      ),
    );
  }
}
