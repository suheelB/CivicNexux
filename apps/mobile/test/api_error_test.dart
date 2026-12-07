import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/l10n/app_localizations.dart';
import 'package:dio/dio.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

DioException _responseError(int status, Object? data) {
  final RequestOptions options = RequestOptions(path: '/auth/otp/verify');
  return DioException(
    requestOptions: options,
    type: DioExceptionType.badResponse,
    response: Response<Object?>(
      requestOptions: options,
      statusCode: status,
      data: data,
    ),
  );
}

void main() {
  test('reads the server code from a detail map', () {
    final ApiException error = ApiException.fromDio(
      _responseError(400, <String, dynamic>{
        'detail': <String, dynamic>{'code': 'otp_invalid'},
      }),
    );

    expect(error.code, 'otp_invalid');
    expect(error.statusCode, 400);
  });

  test('maps a bare 401 and a 500 to local codes', () {
    expect(ApiException.fromDio(_responseError(401, null)).code, 'unauthorized');
    expect(ApiException.fromDio(_responseError(500, null)).code, 'server');
  });

  test('maps transport failures', () {
    final DioException timeout = DioException(
      requestOptions: RequestOptions(path: '/health'),
      type: DioExceptionType.connectionTimeout,
    );
    expect(ApiException.fromDio(timeout).code, 'timeout');
  });

  test('each code has a translated message in both languages', () async {
    final AppLocalizations en = await AppLocalizations.delegate.load(
      const Locale('en'),
    );
    final AppLocalizations kn = await AppLocalizations.delegate.load(
      const Locale('kn'),
    );

    expect(
      localizedApiError(en, const ApiException('otp_invalid')),
      en.errorOtpInvalid,
    );
    expect(
      localizedApiError(kn, const ApiException('otp_invalid')),
      kn.errorOtpInvalid,
    );
    expect(
      localizedApiError(en, const ApiException('otp_rate_limited')),
      en.errorRateLimited,
    );
    expect(
      localizedApiError(kn, const ApiException('network')),
      kn.errorNetwork,
    );
    expect(
      localizedApiError(en, const ApiException('some_future_code')),
      en.errorUnknown,
    );
    expect(localizedApiError(en, StateError('boom')), en.errorUnknown);
  });
}
