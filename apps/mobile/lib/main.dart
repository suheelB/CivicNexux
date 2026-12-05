import 'package:civic_nexus/app.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

void main() {
  // ProviderScope owns every Riverpod provider; nothing else is global.
  runApp(const ProviderScope(child: CivicNexusApp()));
}
