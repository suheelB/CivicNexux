import 'package:civic_nexus/core/auth/auth_api.dart';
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
                  const CivicBrandMark(size: 36),
                  const Spacer(),
                  const CivicStepDots(count: 3, active: 2),
                ],
              ),
              const SizedBox(height: CivicSpace.xxl),
              CivicHeadline(text: l10n.loginTitle),
              const SizedBox(height: CivicSpace.m),
              Text(
                l10n.loginSubtitle,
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
                key: const Key('phone_field'),
                controller: _phone,
                keyboardType: TextInputType.phone,
                textInputAction: TextInputAction.done,
                maxLength: 10,
                autofillHints: const <String>[
                  AutofillHints.telephoneNumberNational,
                ],
                inputFormatters: <TextInputFormatter>[
                  FilteringTextInputFormatter.digitsOnly,
                ],
                onSubmitted: (_) => _submit(),
                style: TextStyle(
                  fontFamily: 'CivicMono',
                  fontSize: 18,
                  letterSpacing: 1.4,
                  color: colors.textPrimary,
                  fontFeatures: const <FontFeature>[
                    FontFeature.tabularFigures(),
                  ],
                ),
                decoration: InputDecoration(
                  labelText: l10n.phoneFieldLabel,
                  hintText: l10n.phoneFieldHint,
                  prefixText: '+91  ',
                  prefixStyle: TextStyle(
                    fontFamily: 'CivicMono',
                    fontSize: 18,
                    color: colors.textSecondary,
                  ),
                ),
              ),
              if (_error != null) ...<Widget>[
                const SizedBox(height: CivicSpace.xs),
                Text(
                  _error!,
                  key: const Key('login_error'),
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
                key: const Key('send_code'),
                onPressed: _sending ? null : _submit,
                child: _sending
                    ? SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(
                          strokeWidth: 2.2,
                          color: colors.accentOn,
                        ),
                      )
                    : Text(l10n.sendCode),
              ),
              const SizedBox(height: CivicSpace.l),
              Text(
                l10n.scopeNote,
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontFamily: 'CivicMono',
                  fontSize: 11,
                  height: 1.5,
                  color: colors.textSecondary,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
