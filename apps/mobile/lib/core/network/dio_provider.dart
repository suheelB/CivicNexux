import 'package:civic_nexus/core/auth/auth_controller.dart';
import 'package:civic_nexus/core/config/app_config.dart';
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Dio without interceptors, used for token refresh and its retry so a 401 from
/// the refresh call can never recurse into the refresh logic.
final Provider<Dio> bareDioProvider = Provider<Dio>((Ref ref) {
  final AppConfig config = ref.watch(appConfigProvider);
  return Dio(
    BaseOptions(
      baseUrl: config.apiBaseUrl,
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 20),
      contentType: Headers.jsonContentType,
    ),
  );
});

/// The app's HTTP client: attaches the bearer token, refreshes once on a 401 and
/// replays the request.
final Provider<Dio> dioProvider = Provider<Dio>((Ref ref) {
  final AppConfig config = ref.watch(appConfigProvider);
  final Dio dio = Dio(
    BaseOptions(
      baseUrl: config.apiBaseUrl,
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 20),
      contentType: Headers.jsonContentType,
    ),
  );
  dio.interceptors.add(AuthInterceptor(ref));
  return dio;
});

/// Adds the access token to every request and handles one 401 refresh per call.
class AuthInterceptor extends QueuedInterceptor {
  AuthInterceptor(this._ref);

  final Ref _ref;

  @override
  void onRequest(RequestOptions options, RequestInterceptorHandler handler) {
    final AuthSession? session = _ref.read(authControllerProvider);
    if (session != null) {
      options.headers['Authorization'] = 'Bearer ${session.accessToken}';
    }
    handler.next(options);
  }

  @override
  Future<void> onError(
    DioException err,
    ErrorInterceptorHandler handler,
  ) async {
    final bool retried = err.requestOptions.extra['retried'] == true;
    if (err.response?.statusCode != 401 || retried) {
      handler.next(err);
      return;
    }

    final String? token = await _ref
        .read(authControllerProvider.notifier)
        .refreshAccessToken();
    if (token == null) {
      handler.next(err);
      return;
    }

    try {
      final Response<dynamic> response = await _ref
          .read(bareDioProvider)
          .request<dynamic>(
            err.requestOptions.path,
            data: err.requestOptions.data,
            queryParameters: err.requestOptions.queryParameters,
            options: Options(
              method: err.requestOptions.method,
              contentType: err.requestOptions.contentType,
              headers: <String, dynamic>{
                ...err.requestOptions.headers,
                'Authorization': 'Bearer $token',
              },
              extra: <String, dynamic>{
                ...err.requestOptions.extra,
                'retried': true,
              },
            ),
          );
      handler.resolve(response);
    } on DioException catch (retryError) {
      handler.next(retryError);
    }
  }
}
