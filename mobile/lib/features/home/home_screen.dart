import 'package:material_ui/material_ui.dart';
import 'package:go_router/go_router.dart';

import '../../core/theme/app_theme.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        const Text(
          'Centro de operaciones',
          style: TextStyle(fontSize: 26, fontWeight: FontWeight.bold),
        ),
        const SizedBox(height: 8),
        const Text(
          'Gestiona recorridos y tiempos de carrera.',
          style: TextStyle(color: Colors.white54),
        ),
        const SizedBox(height: 24),
        Container(
          padding: const EdgeInsets.all(18),
          decoration: BoxDecoration(
            color: AppTheme.surface,
            borderRadius: BorderRadius.circular(16),
          ),
          child: const Row(
            children: [
              Icon(Icons.storage, color: AppTheme.primary),
              SizedBox(width: 12),
              Expanded(
                child: Text('Operación local · Sincronización con núcleo'),
              ),
            ],
          ),
        ),
        const SizedBox(height: 24),
        const Text(
          'OPERACIONES',
          style: TextStyle(color: Colors.white54, letterSpacing: 2),
        ),
        const SizedBox(height: 12),
        _module(
          context,
          Icons.route,
          'Registrar recorrido',
          'GPS, distancia y elevación',
          '/routes',
        ),
        _module(
          context,
          Icons.timer_outlined,
          'Cronometraje',
          'Tiempos y dorsales',
          '/timing',
        ),
        _module(
          context,
          Icons.flag_outlined,
          'Estaciones y dorsales',
          'Vinculación y captura manual offline',
          '/stations',
        ),
        _module(
          context,
          Icons.flag_outlined,
          'Prueba de campo anterior',
          'Recorridos y registros de la prueba 001',
          '/checkpoints',
        ),
        _module(
          context,
          Icons.history,
          'Historial',
          'Consultar registros guardados',
          '/history',
        ),
        _module(
          context,
          Icons.settings_outlined,
          'Configuración',
          'Preferencias de la estación',
          '/settings',
        ),
      ],
    );
  }

  Widget _module(
    BuildContext context,
    IconData icon,
    String title,
    String subtitle,
    String route,
  ) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Material(
        color: AppTheme.surface,
        borderRadius: BorderRadius.circular(16),
        child: ListTile(
          contentPadding: const EdgeInsets.all(16),
          leading: Icon(icon, size: 32, color: AppTheme.primary),
          title: Text(
            title,
            style: const TextStyle(fontWeight: FontWeight.bold),
          ),
          subtitle: Text(subtitle),
          trailing: const Icon(Icons.chevron_right),
          onTap: () => context.go(route),
        ),
      ),
    );
  }
}
