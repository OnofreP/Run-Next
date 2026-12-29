import '../../features/field/field_screen.dart';
import '../../features/stations/station_screen.dart';
import '../state/recording_state.dart';
import '../../features/history/history_screen.dart';
import '../../features/routes/screens/routes_screen.dart';
import '../../features/timing/screens/timing_screen.dart';

import 'package:material_ui/material_ui.dart';
import 'package:go_router/go_router.dart';

import '../theme/app_theme.dart';
import '../../features/home/home_screen.dart';

final appRouter = GoRouter(
  initialLocation: '/',
  redirect: (context, state) {
    if (routeRecording.value && state.uri.path != '/routes') {
      return '/routes';
    }
    return null;
  },
  routes: [
    ShellRoute(
      builder: (context, state, child) {
        return MainLayout(location: state.uri.path, child: child);
      },
      routes: [
        GoRoute(path: '/', builder: (context, state) => const HomeScreen()),
        GoRoute(
          path: '/routes',
          builder: (context, state) => const RoutesScreen(),
        ),
        GoRoute(
          path: '/timing',
          builder: (context, state) => const TimingScreen(),
        ),
        GoRoute(
          path: '/stations',
          builder: (context, state) => const StationScreen(),
        ),
        GoRoute(
          path: '/checkpoints',
          builder: (context, state) => const FieldScreen(),
        ),
        GoRoute(
          path: '/history',
          builder: (context, state) => const HistoryScreen(),
        ),
        GoRoute(
          path: '/settings',
          builder: (context, state) =>
              const ModuleScreen(title: 'Configuración', icon: Icons.settings),
        ),
      ],
    ),
  ],
);

class MainLayout extends StatelessWidget {
  final String location;
  final Widget child;

  const MainLayout({super.key, required this.location, required this.child});

  static const paths = ['/', '/routes', '/timing', '/history'];

  @override
  Widget build(BuildContext context) {
    final index = paths.indexOf(location);

    return ValueListenableBuilder<bool>(
      valueListenable: routeRecording,
      builder: (context, recording, _) {
        return PopScope(
          canPop: !recording,
          child: Scaffold(
            appBar: AppBar(
              title: const Text.rich(
                TextSpan(
                  style: TextStyle(fontSize: 25, fontWeight: FontWeight.w900),
                  children: [
                    TextSpan(text: 'RUN '),
                    TextSpan(
                      text: 'NEXT',
                      style: TextStyle(color: AppTheme.primary),
                    ),
                  ],
                ),
              ),
              actions: [
                IconButton(
                  onPressed: recording ? null : () => context.go('/settings'),
                  icon: const Icon(Icons.settings_outlined),
                ),
              ],
            ),
            body: SafeArea(child: child),
            bottomNavigationBar: recording
                ? null
                : NavigationBar(
                    selectedIndex: index < 0 ? 0 : index,
                    onDestinationSelected: (value) {
                      context.go(paths[value]);
                    },
                    destinations: const [
                      NavigationDestination(
                        icon: Icon(Icons.home_outlined),
                        label: 'Inicio',
                      ),
                      NavigationDestination(
                        icon: Icon(Icons.route),
                        label: 'Rutas',
                      ),
                      NavigationDestination(
                        icon: Icon(Icons.timer_outlined),
                        label: 'Tiempos',
                      ),
                      NavigationDestination(
                        icon: Icon(Icons.history),
                        label: 'Historial',
                      ),
                    ],
                  ),
          ),
        );
      },
    );
  }
}

class ModuleScreen extends StatelessWidget {
  final String title;
  final IconData icon;

  const ModuleScreen({super.key, required this.title, required this.icon});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 70, color: AppTheme.primary),
          const SizedBox(height: 20),
          Text(title, style: const TextStyle(fontSize: 24)),
          const SizedBox(height: 10),
          const Text('Módulo en desarrollo'),
        ],
      ),
    );
  }
}
