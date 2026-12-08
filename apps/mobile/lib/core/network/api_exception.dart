import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:dio/dio.dart';

/// A failed API call with a stable machine-readable [code].
///
/// The API answers errors as `{"detail": {"code": "otp_invalid"}}`; those codes
/// pass through unchanged. Transport failures get one of the local codes
/// (`network`, `timeout`, `server`, `unauthorized`, `validation`, `forbidden`)
/// so the UI never shows English server text.
class ApiException implements Exception {
  const ApiException(this.code, {this.statusCode});

  /// Machine code from the server or from the transport mapping.
  final String code;

  /// HTTP status when a response arrived.
  final int? statusCode;

  /// Map a Dio failure onto an [ApiException].
  factory ApiException.fromDio(DioException error) {
    final Response<dynamic>? response = error.response;
    final String? serverCode = _serverCode(response?.data);
    if (serverCode != null) {
      return ApiException(serverCode, statusCode: response?.statusCode);
    }

    switch (error.type) {
      case DioExceptionType.connectionTimeout:
      case DioExceptionType.sendTimeout:
      case DioExceptionType.receiveTimeout:
      case DioExceptionType.transformTimeout:
        return const ApiException('timeout');
      case DioExceptionType.connectionError:
        return const ApiException('network');
      case DioExceptionType.badCertificate:
        return const ApiException('network');
      case DioExceptionType.cancel:
        return const ApiException('unknown');
      case DioExceptionType.badResponse:
        final int status = response?.statusCode ?? 0;
        if (status == 401) {
          return const ApiException('unauthorized', statusCode: 401);
        }
        if (status == 403) {
          return const ApiException('forbidden', statusCode: 403);
        }
        if (status == 422) {
          return const ApiException('validation', statusCode: 422);
        }
        if (status == 429) {
          return const ApiException('rate_limited', statusCode: 429);
        }
        return ApiException('server', statusCode: status);
      case DioExceptionType.unknown:
        return const ApiException('network');
    }
  }

  static String? _serverCode(Object? data) {
    if (data is! Map<dynamic, dynamic>) {
      return null;
    }
    final Object? detail = data['detail'];
    if (detail is Map<dynamic, dynamic> && detail['code'] is String) {
      return detail['code'] as String;
    }
    return null;
  }

  @override
  String toString() => 'ApiException($code, status: $statusCode)';
}

/// Translate an API or transport failure into the active language.
String localizedApiError(AppLocalizations l10n, Object error) {
  if (error is! ApiException) {
    return l10n.errorUnknown;
  }
  switch (error.code) {
    case 'network':
      return l10n.errorNetwork;
    case 'timeout':
      return l10n.errorTimeout;
    case 'server':
      return l10n.errorServer;
    case 'unauthorized':
    case 'token_invalid':
    case 'not_authenticated':
    case 'refresh_invalid':
    case 'account_not_found':
      return l10n.errorUnauthorized;
    case 'forbidden':
    case 'role_forbidden':
      return l10n.errorForbidden;
    case 'rate_limited':
    case 'otp_rate_limited':
      return l10n.errorRateLimited;
    case 'otp_invalid':
      return l10n.errorOtpInvalid;
    case 'otp_delivery_failed':
      return l10n.errorOtpDelivery;
    case 'consent_required':
      return l10n.errorConsentRequired;
    case 'outside_service_area':
      return l10n.errorOutsideServiceArea;
    case 'validation':
      return l10n.errorValidation;
    default:
      return l10n.errorUnknown;
  }
}
