import 'dart:io';

import 'package:dio/dio.dart';

import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/core/network/dio_provider.dart';
import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Talks to the complaint API for the report flow.
abstract class ReportGateway {
  /// Upload a draft. Throws `ApiException` on failure.
  Future<SubmitOutcome> submit(ReportDraft draft);

  /// The AI verdict for a complaint, or `null` while it is still being analysed.
  Future<AiSuggestion?> aiSuggestion(int complaintId);
}

/// Real gateway over Dio.
class ApiReportGateway implements ReportGateway {
  ApiReportGateway(this._dio);

  final Dio _dio;

  @override
  Future<SubmitOutcome> submit(ReportDraft draft) async {
    final FormData form = FormData();
    form.fields
      ..add(MapEntry<String, String>('category', draft.category.apiValue))
      ..add(MapEntry<String, String>('latitude', draft.latitude.toStringAsFixed(6)))
      ..add(MapEntry<String, String>('longitude', draft.longitude.toStringAsFixed(6)))
      ..add(MapEntry<String, String>('client_id', draft.clientId));
    if (draft.accuracyM != null) {
      form.fields.add(
        MapEntry<String, String>('accuracy_m', draft.accuracyM!.toStringAsFixed(1)),
      );
    }
    if (draft.note != null && draft.note!.trim().isNotEmpty) {
      form.fields.add(MapEntry<String, String>('text', draft.note!.trim()));
    }
    for (final String path in draft.photoPaths) {
      form.files.add(
        MapEntry<String, MultipartFile>(
          'photos',
          await MultipartFile.fromFile(path, filename: path.split(Platform.pathSeparator).last),
        ),
      );
    }

    try {
      final Response<Map<String, dynamic>> response = await _dio.post<Map<String, dynamic>>(
        '/complaints',
        data: form,
      );
      final int id = (response.data?['id'] as num).toInt();
      return SubmitOutcome(complaintId: id);
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }

  @override
  Future<AiSuggestion?> aiSuggestion(int complaintId) async {
    try {
      final Response<Map<String, dynamic>> response = await _dio.get<Map<String, dynamic>>(
        '/complaints/$complaintId',
      );
      final Map<String, dynamic> body = response.data ?? <String, dynamic>{};
      final Object? severity = body['ai_severity'];
      if (severity is! String) {
        return null;
      }
      return AiSuggestion(
        category: body['category'] as String? ?? '',
        severity: severity,
        score: (body['ai_score'] as num?)?.toInt(),
      );
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }
}

/// The gateway used by the report flow.
final Provider<ReportGateway> reportGatewayProvider = Provider<ReportGateway>(
  (Ref ref) => ApiReportGateway(ref.watch(dioProvider)),
);
