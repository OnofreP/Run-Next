import 'package:material_ui/material_ui.dart';
import 'package:go_router/go_router.dart';

import '../theme/app_theme.dart';
import '../../features/home/home_screen.dart';

final appRouter = GoRouter(
  initialLocation: '/',
  routes: [
    ShellRoute(
      builder: (context, state, child) {
        return MainLayout(location: state.uri.path, child: child);
      },
      routes: [
        GoRoute(path: '/', builder: (context, state) => const HomeScreen()),
        GoRoute(
          path: '/routes',
          builder: (context, state) =>
              const ModuleScreen(title: 'Recorridos GPS', icon: Icons.route),
        ),
        GoRoute(
          path: '/timing',
          builder: (context, state) => const ModuleScreen(
            title: 'Cronometraje',
            icon: Icons.timer_outlined,
          ),
        ),
        GoRoute(
          path: '/checkpoints',
          builder: (context, state) => const ModuleScreen(
            title: 'Checkpoints',
            icon: Icons.flag_outlined,
          ),
        ),
        GoRoute(
          path: '/history',
          builder: (context, state) =>
              const ModuleScreen(title: 'Historial', icon: Icons.history),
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

    return Scaffold(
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
            onPressed: () => context.go('/settings'),
            icon: const Icon(Icons.settings_outlined),
          ),
        ],
      ),
      body: SafeArea(child: child),
      bottomNavigationBar: NavigationBar(
        selectedIndex: index < 0 ? 0 : index,
        onDestinationSelected: (value) {
          context.go(paths[value]);
        },
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.home_outlined),
            label: 'Inicio',
          ),
          NavigationDestination(icon: Icon(Icons.route), label: 'Rutas'),
          NavigationDestination(
            icon: Icon(Icons.timer_outlined),
            label: 'Tiempos',
          ),
          NavigationDestination(icon: Icon(Icons.history), label: 'Historial'),
        ],
      ),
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
