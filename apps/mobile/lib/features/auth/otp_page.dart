import 'dart:async';

import 'package:civic_nexus/core/auth/auth_api.dart';
import 'package:civic_nexus/core/auth/auth_controller.dart';
import 'package:civic_nexus/core/config/app_config.dart';
import 'package:civic_nexus/core/locale/locale_controller.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/design/aurora.dart';
import 'package:civic_nexus/design/components/civic_panel.dart';
import 'package:civic_nexus/design/tokens.dart';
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
    final CivicColors colors = CivicThemeColors.of(context);

    return Scaffold(
      body: AuroraBackground(
        child: SafeArea(
          child: ListView(
            padding: const EdgeInsets.fromLTRB(
              CivicSpace.xl,
              CivicSpace.l,
              CivicSpace.xl,
              CivicSpace.xl,
            ),
            children: <Widget>[
              Row(
                children: <Widget>[
                  CivicBackButton(
                    semanticLabel: l10n.changeNumber,
                    onPressed: () => context.go('/login'),
                  ),
                  const Spacer(),
                  const CivicStepDots(count: 3, active: 2),
                ],
              ),
              const SizedBox(height: CivicSpace.xxl),
              CivicHeadline(text: l10n.otpTitle),
              const SizedBox(height: CivicSpace.m),
              Text(
                l10n.otpSentTo(widget.phone),
                style: TextStyle(
                  fontFamily: 'CivicSans',
                  fontFamilyFallback: const <String>['CivicSansKn'],
                  fontSize: 15,
                  height: 1.55,
                  color: colors.textSecondary,
                ),
              ),
              const SizedBox(height: CivicSpace.xxl),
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
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontFamily: 'CivicMono',
                  fontSize: 30,
                  height: 1.3,
                  letterSpacing: 12,
                  fontWeight: FontWeight.w600,
                  color: colors.textPrimary,
                  fontFeatures: const <FontFeature>[
                    FontFeature.tabularFigures(),
                  ],
                ),
                decoration: InputDecoration(
                  labelText: l10n.otpFieldLabel,
                  counterText: '',
                ),
              ),
              if (_error != null) ...<Widget>[
                const SizedBox(height: CivicSpace.xs),
                Text(
                  _error!,
                  key: const Key('otp_error'),
                  style: TextStyle(
                    fontFamily: 'CivicSans',
                    fontFamilyFallback: const <String>['CivicSansKn'],
                    fontSize: 14,
                    height: 1.5,
                    color: colors.danger,
                  ),
                ),
              ],
              const SizedBox(height: CivicSpace.xl),
              FilledButton(
                key: const Key('verify_code'),
                onPressed: _verifying ? null : _verify,
                child: _verifying
                    ? SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(
                          strokeWidth: 2.2,
                          color: colors.accentOn,
                        ),
                      )
                    : Text(l10n.verifyCode),
              ),
              const SizedBox(height: CivicSpace.m),
              if (_resendIn > 0)
                Text(
                  l10n.resendIn(_resendIn),
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    fontFamily: 'CivicMono',
                    fontSize: 11,
                    height: 1.5,
                    color: colors.textSecondary,
                  ),
                ),
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: <Widget>[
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
            ],
          ),
        ),
      ),
    );
  }
}
