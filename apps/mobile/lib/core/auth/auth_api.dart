import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/core/network/dio_provider.dart';
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Access/refresh token pair returned by the API.
class AuthTokens {
  const AuthTokens({required this.accessToken, required this.refreshToken});

  /// Parse `{"access_token": ..., "refresh_token": ...}`.
  factory AuthTokens.fromJson(Map<String, dynamic> json) {
    return AuthTokens(
      accessToken: json['access_token'] as String,
      refreshToken: json['refresh_token'] as String,
    );
  }

  /// Bearer token for API calls.
  final String accessToken;

  /// Long-lived token used to rotate the pair.
  final String refreshToken;
}

/// What `POST /auth/otp/request` reports about the sent code.
class OtpChallenge {
  const OtpChallenge({
    required this.expiresInSeconds,
    required this.resendAfterSeconds,
  });

  /// How long the code stays valid.
  final int expiresInSeconds;

  /// Minimum wait before asking for another code.
  final int resendAfterSeconds;
}

/// Citizen authentication calls. Every failure surfaces as [ApiException].
class AuthApi {
  AuthApi({required Dio dio, required Dio tokenDio})
    : _dio = dio,
      _tokenDio = tokenDio;

  final Dio _dio;
  final Dio _tokenDio;

  /// Ask the API to SMS a login code to [phone] (national or E.164 form).
  Future<OtpChallenge> requestOtp({
    required String phone,
    required String locale,
  }) async {
    try {
      final Response<Map<String, dynamic>> response = await _dio
          .post<Map<String, dynamic>>(
            '/auth/otp/request',
            data: <String, dynamic>{'phone': phone, 'locale': locale},
          );
      final Map<String, dynamic> body = response.data ?? <String, dynamic>{};
      return OtpChallenge(
        expiresInSeconds: body['expires_in_seconds'] as int? ?? 300,
        resendAfterSeconds: body['resend_after_seconds'] as int? ?? 60,
      );
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }

  /// Exchange a code for tokens. [consentVersion] is required on first login.
  Future<AuthTokens> verifyOtp({
    required String phone,
    required String code,
    required String consentVersion,
    required String locale,
  }) async {
    try {
      final Response<Map<String, dynamic>> response = await _dio
          .post<Map<String, dynamic>>(
            '/auth/otp/verify',
            data: <String, dynamic>{
              'phone': phone,
              'code': code,
              'consent_version': consentVersion,
              'locale': locale,
            },
          );
      final Map<String, dynamic> body = response.data ?? <String, dynamic>{};
      final Map<String, dynamic> tokens =
          (body['tokens'] as Map<String, dynamic>?) ?? <String, dynamic>{};
      return AuthTokens.fromJson(tokens);
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }

  /// Rotate a refresh token. Uses the interceptor-free client on purpose.
  Future<AuthTokens> refresh(String refreshToken) async {
    try {
      final Response<Map<String, dynamic>> response = await _tokenDio
          .post<Map<String, dynamic>>(
            '/auth/refresh',
            data: <String, dynamic>{'refresh_token': refreshToken},
          );
      return AuthTokens.fromJson(response.data ?? <String, dynamic>{});
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }

  /// Revoke a refresh token; best effort, so a network failure is ignored.
  Future<void> logout(String refreshToken) async {
    try {
      await _dio.post<void>(
        '/auth/logout',
        data: <String, dynamic>{'refresh_token': refreshToken},
      );
    } on DioException {
      // The local session is cleared either way.
    }
  }

  /// DPDP data-deletion request for the signed-in account.
  Future<void> deleteAccount() async {
    try {
      await _dio.delete<void>('/me');
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }
}

/// The API client used by the auth screens.
final Provider<AuthApi> authApiProvider = Provider<AuthApi>(
  (Ref ref) => AuthApi(
    dio: ref.watch(dioProvider),
    tokenDio: ref.watch(bareDioProvider),
  ),
);
