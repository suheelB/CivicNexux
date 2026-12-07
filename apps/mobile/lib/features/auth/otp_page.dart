import 'dart:async';

import 'package:civic_nexus/core/auth/auth_api.dart';
import 'package:civic_nexus/core/auth/auth_controller.dart';
import 'package:civic_nexus/core/config/app_config.dart';
import 'package:civic_nexus/core/locale/locale_controller.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

/// Six-digit code entry. A successful verify stores the session and the router
/// moves on to home by itself.
class OtpPage extends ConsumerStatefulWidget {
  const OtpPage({super.key, required this.phone});

  /// Number the code was sent to, as the citizen typed it.
  final String phone;

  @override
  ConsumerState<OtpPage> createState() => _OtpPageState();
}

class _OtpPageState extends ConsumerState<OtpPage> {
  final TextEditingController _code = TextEditingController();
  String? _error;
  bool _verifying = false;
  bool _resending = false;
  int _resendIn = 0;
  Timer? _timer;

  @override
  void dispose() {
    _timer?.cancel();
    _code.dispose();
    super.dispose();
  }

  void _startCountdown(int seconds) {
    _timer?.cancel();
    setState(() => _resendIn = seconds);
    if (seconds <= 0) {
      return;
    }
    _timer = Timer.periodic(const Duration(seconds: 1), (Timer timer) {
      if (!mounted) {
        timer.cancel();
        return;
      }
      setState(() => _resendIn -= 1);
      if (_resendIn <= 0) {
        timer.cancel();
      }
    });
  }

  Future<void> _verify() async {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final String code = _code.text.trim();
    if (code.length != 6) {
      setState(() => _error = l10n.errorOtpInvalid);
      return;
    }

    setState(() {
      _verifying = true;
      _error = null;
    });

    try {
      final AuthTokens tokens = await ref
          .read(authApiProvider)
          .verifyOtp(
            phone: widget.phone,
            code: code,
            consentVersion: ref.read(appConfigProvider).consentVersion,
            locale: ref.read(localeControllerProvider).languageCode,
          );
      await ref.read(authControllerProvider.notifier).save(tokens);
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      setState(() => _error = localizedApiError(l10n, error));
    } finally {
      if (mounted) {
        setState(() => _verifying = false);
      }
    }
  }

  Future<void> _resend() async {
    final AppLocalizations l10n = AppLocalizations.of(context);
    setState(() {
      _resending = true;
      _error = null;
    });
    try {
      final OtpChallenge challenge = await ref
          .read(authApiProvider)
          .requestOtp(
            phone: widget.phone,
            locale: ref.read(localeControllerProvider).languageCode,
          );
      if (!mounted) {
        return;
      }
      _startCountdown(challenge.resendAfterSeconds);
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      setState(() => _error = localizedApiError(l10n, error));
    } finally {
      if (mounted) {
        setState(() => _resending = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final AppLocalizations l10n = AppLocalizations.of(context);
    final ThemeData theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.otpTitle)),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: <Widget>[
            Icon(
              Icons.password_outlined,
              size: 56,
              color: theme.colorScheme.primary,
            ),
            const SizedBox(height: 16),
            Text(
              l10n.otpSentTo(widget.phone),
              style: theme.textTheme.bodyLarge,
            ),
            const SizedBox(height: 24),
            TextField(
              key: const Key('otp_field'),
              controller: _code,
              keyboardType: TextInputType.number,
              textInputAction: TextInputAction.done,
              maxLength: 6,
              autofillHints: const <String>[AutofillHints.oneTimeCode],
              inputFormatters: <TextInputFormatter>[
                FilteringTextInputFormatter.digitsOnly,
              ],
              onSubmitted: (_) => _verify(),
              style: theme.textTheme.headlineSmall?.copyWith(letterSpacing: 8),
              decoration: InputDecoration(
                labelText: l10n.otpFieldLabel,
                border: const OutlineInputBorder(),
              ),
            ),
            if (_error != null) ...<Widget>[
              const SizedBox(height: 8),
              Text(
                _error!,
                key: const Key('otp_error'),
                style: theme.textTheme.bodyMedium?.copyWith(
                  color: theme.colorScheme.error,
                ),
              ),
            ],
            const SizedBox(height: 24),
            SizedBox(
              height: 56,
              child: FilledButton(
                key: const Key('verify_code'),
                onPressed: _verifying ? null : _verify,
                child: _verifying
                    ? const SizedBox(
                        width: 22,
                        height: 22,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : Text(l10n.verifyCode),
              ),
            ),
            const SizedBox(height: 8),
            if (_resendIn > 0)
              Text(
                l10n.resendIn(_resendIn),
                textAlign: TextAlign.center,
                style: theme.textTheme.bodySmall,
              ),
            TextButton(
              key: const Key('resend_code'),
              onPressed: _resending || _resendIn > 0 ? null : _resend,
              child: Text(l10n.resendCode),
            ),
            TextButton(
              key: const Key('change_number'),
              onPressed: () => context.go('/login'),
              child: Text(l10n.changeNumber),
            ),
          ],
        ),
      ),
    );
  }
}
