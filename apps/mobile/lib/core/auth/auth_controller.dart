import 'package:civic_nexus/core/auth/auth_api.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/core/storage/preferences.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// A signed-in session: the token pair the API issued.
///
/// Tokens are kept in SharedPreferences for this foundation chunk. `shortcut:
/// plain-text storage, move to flutter_secure_storage before release.`
class AuthSession {
  const AuthSession({required this.accessToken, required this.refreshToken});

  /// Bearer token.
  final String accessToken;

  /// Rotation token.
  final String refreshToken;
}

/// Holds the signed-in session and performs the refresh / sign-out calls.
class AuthController extends Notifier<AuthSession?> {
  static const String _accessKey = 'auth.access_token';
  static const String _refreshKey = 'auth.refresh_token';

  Future<String?>? _refreshing;

  @override
  AuthSession? build() {
    final SharedPreferences prefs = ref.read(sharedPreferencesProvider);
    final String? access = prefs.getString(_accessKey);
    final String? refresh = prefs.getString(_refreshKey);
    if (access == null || refresh == null) {
      return null;
    }
    return AuthSession(accessToken: access, refreshToken: refresh);
  }

  /// Persist a freshly issued token pair.
  Future<void> save(AuthTokens tokens) async {
    final SharedPreferences prefs = ref.read(sharedPreferencesProvider);
    await prefs.setString(_accessKey, tokens.accessToken);
    await prefs.setString(_refreshKey, tokens.refreshToken);
    state = AuthSession(
      accessToken: tokens.accessToken,
      refreshToken: tokens.refreshToken,
    );
  }

  /// Refresh the access token once, even when several requests fail together.
  ///
  /// Returns the new access token, or `null` when the session is gone (the user
  /// is signed out as a result).
  Future<String?> refreshAccessToken() {
    final Future<String?>? inFlight = _refreshing;
    if (inFlight != null) {
      return inFlight;
    }
    final AuthSession? session = state;
    if (session == null) {
      return Future<String?>.value();
    }
    final Future<String?> attempt = _refresh(session.refreshToken);
    _refreshing = attempt;
    return attempt.whenComplete(() => _refreshing = null);
  }

  Future<String?> _refresh(String refreshToken) async {
    try {
      final AuthTokens tokens = await ref
          .read(authApiProvider)
          .refresh(refreshToken);
      await save(tokens);
      return tokens.accessToken;
    } on ApiException {
      await signOut();
      return null;
    }
  }

  /// Drop the local session. The API call is best effort.
  Future<void> signOut() async {
    final AuthSession? session = state;
    state = null;
    final SharedPreferences prefs = ref.read(sharedPreferencesProvider);
    await prefs.remove(_accessKey);
    await prefs.remove(_refreshKey);
    if (session != null) {
      await ref.read(authApiProvider).logout(session.refreshToken);
    }
  }

  /// DPDP deletion: erase the account on the server, then clear the session.
  Future<void> deleteAccount() async {
    await ref.read(authApiProvider).deleteAccount();
    await signOut();
  }
}

/// The active session, or `null` when signed out.
final NotifierProvider<AuthController, AuthSession?> authControllerProvider =
    NotifierProvider<AuthController, AuthSession?>(AuthController.new);
