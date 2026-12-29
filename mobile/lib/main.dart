import 'features/field/field_sync.dart';
import 'features/stations/station_sync.dart';
import 'features/routes/services/route_service.dart';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/router/app_router.dart';
import 'core/theme/app_theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  await RouteService().recoverInterruptedRoutes();

  FieldSync.instance.start();
  StationSync.instance.start();

  runApp(const ProviderScope(child: RunNextApp()));
}

class RunNextApp extends StatelessWidget {
  const RunNextApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp.router(
      title: 'Run Next',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.dark,
      routerConfig: appRouter,
    );
  }
}
