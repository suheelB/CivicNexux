import 'package:civic_nexus/design/tokens.dart';
import 'package:flutter/widgets.dart';

/// Whether motion is allowed at all, and which duration a caller should use.
///
/// Two inputs decide it: the OS "remove animations" accessibility setting and
/// the in-app reduce-motion switch. When either asks for less motion, every
/// duration becomes zero and ambient animation is dropped.
@immutable
class CivicMotionData {
  const CivicMotionData({required this.animate});

  /// False means: no animation, ever. Transitions still resolve instantly.
  final bool animate;

  /// Duration for a token, collapsed to zero when motion is off.
  Duration duration(Duration token) => animate ? token : Duration.zero;
}

/// Provides [CivicMotionData] to the whole app. Installed once by the root
/// widget; components read it with [CivicMotion.of].
class CivicMotionScope extends InheritedWidget {
  const CivicMotionScope({
    super.key,
    required this.data,
    required super.child,
  });

  final CivicMotionData data;

  @override
  bool updateShouldNotify(CivicMotionScope oldWidget) => data != oldWidget.data;

  /// Motion policy for [context], defaulting to "animate" when no scope exists
  /// (component tests and the gallery previews keep working without one).
  static CivicMotionData of(BuildContext context) {
    final CivicMotionScope? scope =
        context.dependOnInheritedWidgetOfExactType<CivicMotionScope>();
    return scope?.data ?? const CivicMotionData(animate: true);
  }
}

/// Provides the "lite effects" decision (drop blur and extra layers) to the
/// component tree, so no component has to read Riverpod directly.
class CivicEffectsScope extends InheritedWidget {
  const CivicEffectsScope({
    super.key,
    required this.lite,
    required super.child,
  });

  /// True when blur and extra effect layers must be skipped.
  final bool lite;

  @override
  bool updateShouldNotify(CivicEffectsScope oldWidget) =>
      lite != oldWidget.lite;

  /// Effects policy for [context]; full effects when no scope is installed.
  static CivicEffectsScope of(BuildContext context) {
    return context
            .dependOnInheritedWidgetOfExactType<CivicEffectsScope>() ??
        const CivicEffectsScope(lite: false, child: SizedBox.shrink());
  }
}

/// Shared animation helpers so components behave identically.
abstract final class CivicAnim {
  /// A curve that respects the local motion policy: identity when motion is off.
  static Curve curve(BuildContext context, Curve curve) {
    return CivicMotionScope.of(context).animate ? curve : Curves.linear;
  }

  /// The standard entrance animation: fade + 8px rise, once.
  static Widget riseFade({
    required BuildContext context,
    required Animation<double> animation,
    required Widget child,
  }) {
    final CivicMotionData motion = CivicMotionScope.of(context);
    if (!motion.animate) {
      return child;
    }
    final Animation<double> curved = CurvedAnimation(
      parent: animation,
      curve: CivicCurves.emphasised,
    );
    return FadeTransition(
      opacity: curved,
      child: SlideTransition(
        position: Tween<Offset>(
          begin: const Offset(0, 0.03),
          end: Offset.zero,
        ).animate(curved),
        child: child,
      ),
    );
  }
}
