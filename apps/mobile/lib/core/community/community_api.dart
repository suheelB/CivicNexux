import 'package:civic_nexus/core/community/community_models.dart';
import 'package:civic_nexus/core/network/api_exception.dart';
import 'package:civic_nexus/core/network/dio_provider.dart';
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Reads and writes the tracking endpoints: my complaints, the timeline, upvotes,
/// reopen, the nearby map, ward transparency and the notification inbox.
abstract class CommunityApi {
  /// The caller's own complaints, newest first.
  Future<List<ComplaintSummary>> myComplaints();

  /// One complaint with its audit events, oldest first.
  Future<ComplaintTimeline> timeline(int complaintId);

  /// Say "I have this problem too".
  Future<UpvoteResult> upvote(int complaintId);

  /// Reopen a resolved complaint with a reason.
  Future<void> reopen(int complaintId, String reason);

  /// Open complaints near a point.
  Future<List<NearbyIssue>> nearby({
    required double latitude,
    required double longitude,
    int radiusM,
  });

  /// Every ward's open/resolved counts and average resolution time.
  Future<List<WardStat>> wards();

  /// The caller's notification history, newest first.
  Future<List<AppNotification>> notifications();
}

/// The real client over Dio.
class ApiCommunityApi implements CommunityApi {
  ApiCommunityApi(this._dio);

  final Dio _dio;

  @override
  Future<List<ComplaintSummary>> myComplaints() async {
    try {
      final Response<List<dynamic>> response = await _dio.get<List<dynamic>>(
        '/complaints/mine',
        queryParameters: <String, dynamic>{'limit': 50},
      );
      return <ComplaintSummary>[
        for (final dynamic row in response.data ?? const <dynamic>[])
          _summary(row as Map<String, dynamic>),
      ];
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }

  @override
  Future<ComplaintTimeline> timeline(int complaintId) async {
    try {
      final Response<Map<String, dynamic>> response = await _dio
          .get<Map<String, dynamic>>('/complaints/$complaintId/timeline');
      return _timeline(response.data ?? <String, dynamic>{});
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }

  @override
  Future<UpvoteResult> upvote(int complaintId) async {
    try {
      final Response<Map<String, dynamic>> response = await _dio
          .post<Map<String, dynamic>>('/complaints/$complaintId/upvote');
      final Map<String, dynamic> body = response.data ?? <String, dynamic>{};
      return UpvoteResult(
        affectedCount: (body['affected_count'] as num?)?.toInt() ?? 0,
        counted: body['counted'] == true,
      );
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }

  @override
  Future<void> reopen(int complaintId, String reason) async {
    try {
      await _dio.post<Map<String, dynamic>>(
        '/complaints/$complaintId/reopen',
        data: <String, dynamic>{'reason': reason},
      );
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }

  @override
  Future<List<NearbyIssue>> nearby({
    required double latitude,
    required double longitude,
    int radiusM = 1000,
  }) async {
    try {
      final Response<Map<String, dynamic>> response = await _dio.get<Map<String, dynamic>>(
        '/public/complaints',
        queryParameters: <String, dynamic>{
          'near_lat': latitude,
          'near_lon': longitude,
          'radius_m': radiusM,
          'open_only': true,
          'limit': 50,
        },
      );
      final List<dynamic> items =
          (response.data?['items'] as List<dynamic>?) ?? const <dynamic>[];
      return <NearbyIssue>[
        for (final dynamic row in items)
          NearbyIssue(
            id: ((row as Map<String, dynamic>)['id'] as num).toInt(),
            category: parseCategory(row['category']),
            status: ComplaintStateApi.fromApiValue(row['status'] as String?),
            latitude: (row['latitude'] as num).toDouble(),
            longitude: (row['longitude'] as num).toDouble(),
            affectedCount: (row['affected_count'] as num?)?.toInt() ?? 1,
            createdAt: parseTimestamp(row['created_at']),
          ),
      ];
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }

  @override
  Future<List<WardStat>> wards() async {
    try {
      final Response<Map<String, dynamic>> response = await _dio.get<Map<String, dynamic>>(
        '/public/wards',
      );
      final List<dynamic> items =
          (response.data?['items'] as List<dynamic>?) ?? const <dynamic>[];
      return <WardStat>[
        for (final dynamic row in items)
          WardStat(
            code: (row as Map<String, dynamic>)['code'] as String? ?? '',
            wardNumber: (row['ward_number'] as num?)?.toInt() ?? 0,
            nameEn: row['name_en'] as String? ?? '',
            nameKn: row['name_kn'] as String? ?? '',
            openCount: (row['open_count'] as num?)?.toInt() ?? 0,
            resolvedCount: (row['resolved_count'] as num?)?.toInt() ?? 0,
            avgResolutionHours: (row['avg_resolution_hours'] as num?)?.toDouble(),
          ),
      ];
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }

  @override
  Future<List<AppNotification>> notifications() async {
    try {
      final Response<List<dynamic>> response = await _dio.get<List<dynamic>>(
        '/notifications',
        queryParameters: <String, dynamic>{'limit': 50},
      );
      return <AppNotification>[
        for (final dynamic row in response.data ?? const <dynamic>[])
          AppNotification(
            id: ((row as Map<String, dynamic>)['id'] as num).toInt(),
            complaintId: (row['complaint_id'] as num).toInt(),
            title: row['title'] as String? ?? '',
            body: row['body'] as String? ?? '',
            createdAt: parseTimestamp(row['created_at']),
          ),
      ];
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }

  ComplaintSummary _summary(Map<String, dynamic> row) {
    final Map<String, dynamic>? ward = row['ward'] as Map<String, dynamic>?;
    return ComplaintSummary(
      id: (row['id'] as num).toInt(),
      category: parseCategory(row['category']),
      status: ComplaintStateApi.fromApiValue(row['status'] as String?),
      affectedCount: (row['affected_count'] as num?)?.toInt() ?? 1,
      createdAt: parseTimestamp(row['created_at']),
      severity: row['severity'] as String?,
      wardName: ward?['name_en'] as String?,
    );
  }

  ComplaintTimeline _timeline(Map<String, dynamic> body) {
    final List<dynamic> items = (body['items'] as List<dynamic>?) ?? const <dynamic>[];
    return ComplaintTimeline(
      complaintId: (body['complaint_id'] as num?)?.toInt() ?? 0,
      category: parseCategory(body['category']),
      status: ComplaintStateApi.fromApiValue(body['status'] as String?),
      affectedCount: (body['affected_count'] as num?)?.toInt() ?? 1,
      createdAt: parseTimestamp(body['created_at']),
      beforePhotoUrls: <String>[
        for (final dynamic url in (body['before_photo_urls'] as List<dynamic>?) ?? const <dynamic>[])
          url as String,
      ],
      afterPhotoUrl: body['after_photo_url'] as String?,
      items: <TimelineEntry>[
        for (final dynamic row in items)
          TimelineEntry(
            eventType: (row as Map<String, dynamic>)['event_type'] as String? ?? '',
            createdAt: parseTimestamp(row['created_at']),
            fromStatus: row['from_status'] is String
                ? ComplaintStateApi.fromApiValue(row['from_status'] as String)
                : null,
            toStatus: row['to_status'] is String
                ? ComplaintStateApi.fromApiValue(row['to_status'] as String)
                : null,
            note: row['note'] as String?,
          ),
      ],
    );
  }
}

/// Gateway used by the tracking screens; overridden with a fake in tests.
final Provider<CommunityApi> communityApiProvider = Provider<CommunityApi>(
  (Ref ref) => ApiCommunityApi(ref.watch(dioProvider)),
);

/// The citizen's own complaints.
final AutoDisposeFutureProvider<List<ComplaintSummary>> myComplaintsProvider =
    FutureProvider.autoDispose<List<ComplaintSummary>>(
      (Ref ref) => ref.watch(communityApiProvider).myComplaints(),
    );

/// One complaint's timeline.
final AutoDisposeFutureProviderFamily<ComplaintTimeline, int> complaintTimelineProvider =
    FutureProvider.autoDispose.family<ComplaintTimeline, int>(
      (Ref ref, int id) => ref.watch(communityApiProvider).timeline(id),
    );

/// Ward transparency numbers.
final AutoDisposeFutureProvider<List<WardStat>> wardStatsProvider =
    FutureProvider.autoDispose<List<WardStat>>(
      (Ref ref) => ref.watch(communityApiProvider).wards(),
    );

/// The citizen's notification inbox.
final AutoDisposeFutureProvider<List<AppNotification>> notificationsProvider =
    FutureProvider.autoDispose<List<AppNotification>>(
      (Ref ref) => ref.watch(communityApiProvider).notifications(),
    );
