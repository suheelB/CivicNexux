import 'package:civic_nexus/core/auth/auth_api.dart';
import 'package:civic_nexus/core/locale/locale_controller.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

/// Phone-number entry: asks the API to SMS a login code.
class LoginPage extends ConsumerStatefulWidget {
  const LoginPage({super.key});

  @override
  ConsumerState<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends ConsumerState<LoginPage> {
  final TextEditingController _phone = TextEditingController();
  String? _error;
  bool _sending = false;

  @override
  void dispose() {
    _phone.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final String digits = _phone.text.trim();
    if (!RegExp(r'^[6-9][0-9]{9}$').hasMatch(digits)) {
      setState(() => _error = l10n.phoneInvalid);
      return;
    }

    setState(() {
      _sending = true;
      _error = null;
    });

    try {
      await ref
          .read(authApiProvider)
          .requestOtp(
            phone: digits,
            locale: ref.read(localeControllerProvider).languageCode,
          );
      if (!mounted) {
        return;
      }
      context.go('/otp', extra: digits);
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      setState(() => _error = localizedApiError(l10n, error));
    } finally {
      if (mounted) {
        setState(() => _sending = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final ThemeData theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.loginTitle)),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: <Widget>[
            Icon(
              Icons.sms_outlined,
              size: 56,
              color: theme.colorScheme.primary,
            ),
            const SizedBox(height: 16),
            Text(l10n.loginSubtitle, style: theme.textTheme.bodyLarge),
            const SizedBox(height: 24),
            TextField(
              key: const Key('phone_field'),
              controller: _phone,
              keyboardType: TextInputType.phone,
              textInputAction: TextInputAction.done,
              maxLength: 10,
              autofillHints: const <String>[AutofillHints.telephoneNumberNational],
              inputFormatters: <TextInputFormatter>[
                FilteringTextInputFormatter.digitsOnly,
              ],
              onSubmitted: (_) => _submit(),
              decoration: InputDecoration(
                labelText: l10n.phoneFieldLabel,
                hintText: l10n.phoneFieldHint,
                prefixText: '+91 ',
                border: const OutlineInputBorder(),
              ),
            ),
            if (_error != null) ...<Widget>[
              const SizedBox(height: 8),
              Text(
                _error!,
                key: const Key('login_error'),
                style: theme.textTheme.bodyMedium?.copyWith(
                  color: theme.colorScheme.error,
                ),
              ),
            ],
            const SizedBox(height: 24),
            SizedBox(
              height: 56,
              child: FilledButton(
                key: const Key('send_code'),
                onPressed: _sending ? null : _submit,
                child: _sending
                    ? const SizedBox(
                        width: 22,
                        height: 22,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : Text(l10n.sendCode),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
