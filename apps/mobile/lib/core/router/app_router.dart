import 'package:civic_nexus/core/auth/auth_controller.dart';
import 'package:civic_nexus/core/bootstrap/splash_providers.dart';
import 'package:civic_nexus/core/onboarding/onboarding_controller.dart';
import 'package:civic_nexus/core/reports/report_models.dart';
import 'package:civic_nexus/features/auth/login_page.dart';
import 'package:civic_nexus/features/auth/otp_page.dart';
import 'package:civic_nexus/features/consent/consent_page.dart';
import 'package:civic_nexus/features/dev/gallery_page.dart';
import 'package:civic_nexus/features/home/home_page.dart';
import 'package:civic_nexus/features/language/language_page.dart';
import 'package:civic_nexus/features/report/report_page.dart';
import 'package:civic_nexus/features/nearby/nearby_page.dart';
import 'package:civic_nexus/features/settings/settings_page.dart';
import 'package:civic_nexus/features/splash/splash_page.dart';
import 'package:civic_nexus/features/tracking/complaint_detail_page.dart';
import 'package:civic_nexus/features/tracking/my_complaints_page.dart';
import 'package:civic_nexus/features/updates/updates_page.dart';
import 'package:civic_nexus/features/wards/wards_page.dart';
import 'package:flutter/foundation.dart' show kDebugMode;
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

const String _splash = '/splash';
const String _language = '/language';
const String _consent = '/consent';
const String _login = '/login';
const String _otp = '/otp';
const String _home = '/home';

/// Route names that are valid while signed out.
const Set<String> _signedOutPaths = <String>{_login, _otp};

/// Notifies GoRouter whenever a gate changes, so the redirect re-runs.
class _RouterRefresh extends ChangeNotifier {
  _RouterRefresh(Ref ref) {
    ref.listen<OnboardingState>(
      onboardingControllerProvider,
      (OnboardingState? _, OnboardingState __) => notifyListeners(),
    );
    ref.listen<AuthSession?>(
      authControllerProvider,
      (AuthSession? _, AuthSession? __) => notifyListeners(),
    );
    ref.listen<bool>(
      splashDoneProvider,
      (bool? _, bool __) => notifyListeners(),
    );
  }
}

/// The single router: splash -> language -> consent -> login -> home.
///
/// Redirects run on every gate change, so accepting consent or signing in moves
/// the citizen on without any screen pushing routes itself.
final Provider<GoRouter> appRouterProvider = Provider<GoRouter>((Ref ref) {
  final _RouterRefresh refresh = _RouterRefresh(ref);
  ref.onDispose(refresh.dispose);

  return GoRouter(
    initialLocation: _splash,
    refreshListenable: refresh,
    redirect: (BuildContext context, GoRouterState state) {
      final String path = state.uri.path;

      if (!ref.read(splashDoneProvider)) {
        return path == _splash ? null : _splash;
      }

      final OnboardingState onboarding = ref.read(onboardingControllerProvider);
      if (!onboarding.languageChosen) {
        return path == _language ? null : _language;
      }
      if (!onboarding.consented) {
        return path == _consent ? null : _consent;
      }

      final bool signedIn = ref.read(authControllerProvider) != null;
      if (!signedIn) {
        return _signedOutPaths.contains(path) ? null : _login;
      }
      if (path == _splash ||
          path == _language ||
          path == _consent ||
          _signedOutPaths.contains(path)) {
        return _home;
      }
      return null;
    },
    routes: <RouteBase>[
      GoRoute(path: _splash, builder: (_, GoRouterState __) => const SplashPage()),
      GoRoute(
        path: _language,
        builder: (_, GoRouterState __) => const LanguagePage(),
      ),
      GoRoute(path: _consent, builder: (_, GoRouterState __) => const ConsentPage()),
      GoRoute(path: _login, builder: (_, GoRouterState __) => const LoginPage()),
      GoRoute(
        path: _otp,
        builder: (_, GoRouterState state) =>
            OtpPage(phone: state.extra is String ? state.extra! as String : ''),
      ),
      GoRoute(path: _home, builder: (_, GoRouterState __) => const HomePage()),
      GoRoute(
        path: '/report',
        builder: (_, GoRouterState state) => ReportPage(
          category: state.extra is ReportCategory
              ? state.extra! as ReportCategory
              : null,
        ),
      ),
      GoRoute(
        path: '/settings',
        builder: (_, GoRouterState __) => const SettingsPage(),
      ),
      // Chunk 10 tracking. These four are reached from home; the detail route is
      // also where a notification deep link lands (see pendingDeepLinkProvider).
      GoRoute(
        path: '/complaints',
        builder: (_, GoRouterState __) => const MyComplaintsPage(),
      ),
      GoRoute(
        path: '/complaints/:id',
        builder: (_, GoRouterState state) => ComplaintDetailPage(
          complaintId: int.tryParse(state.pathParameters['id'] ?? '') ?? 0,
        ),
      ),
      GoRoute(
        path: '/nearby',
        builder: (_, GoRouterState __) => const NearbyPage(),
      ),
      GoRoute(path: '/wards', builder: (_, GoRouterState __) => const WardsPage()),
      GoRoute(
        path: '/updates',
        builder: (_, GoRouterState __) => const UpdatesPage(),
      ),
      // Design-system gallery: review only, never shipped in release builds.
      if (kDebugMode)
        GoRoute(
          path: '/dev/gallery',
          builder: (_, GoRouterState __) => const GalleryPage(),
        ),
    ],
  );
});
