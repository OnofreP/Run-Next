import 'package:material_ui/material_ui.dart';
import 'package:share_plus/share_plus.dart';

import '../timing/services/race_service.dart';
import '../timing/screens/results_screen.dart';
import '../routes/services/route_service.dart';
import '../../core/utils/time_formatter.dart';

class HistoryScreen extends StatelessWidget {
  const HistoryScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return const DefaultTabController(
      length: 2,
      child: Column(
        children: [
          TabBar(
            tabs: [
              Tab(icon: Icon(Icons.timer_outlined), text: 'Carreras'),
              Tab(icon: Icon(Icons.route), text: 'Recorridos'),
            ],
          ),
          Expanded(
            child: TabBarView(children: [_RaceHistory(), _RouteHistory()]),
          ),
        ],
      ),
    );
  }
}

class _RaceHistory extends StatefulWidget {
  const _RaceHistory();

  @override
  State<_RaceHistory> createState() => _RaceHistoryState();
}

class _RaceHistoryState extends State<_RaceHistory> {
  late final _future = RaceService().getRaces();

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<List<Map<String, Object?>>>(
      future: _future,
      builder: (context, snapshot) {
        if (snapshot.hasError) {
          return Center(child: Text('${snapshot.error}'));
        }

        if (!snapshot.hasData) {
          return const Center(child: CircularProgressIndicator());
        }

        final races = snapshot.data!;

        if (races.isEmpty) {
          return const Center(child: Text('Sin carreras registradas'));
        }

        return ListView(
          padding: const EdgeInsets.all(16),
          children: [
            for (final race in races)
              Card(
                child: ListTile(
                  leading: const Icon(Icons.emoji_events),
                  title: Text('${race['name']}'),
                  subtitle: Text(
                    '${(race['distance_m'] as num) / 1000} km'
                    ' · ${race['status']}',
                  ),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () {
                    Navigator.of(context).push(
                      MaterialPageRoute<void>(
                        builder: (_) => ResultsScreen(
                          raceId: race['id'] as String,
                          raceName: race['name'] as String,
                        ),
                      ),
                    );
                  },
                ),
              ),
          ],
        );
      },
    );
  }
}

class _RouteHistory extends StatefulWidget {
  const _RouteHistory();

  @override
  State<_RouteHistory> createState() => _RouteHistoryState();
}

class _RouteHistoryState extends State<_RouteHistory> {
  final _service = RouteService();

  late final _future = _service.getRoutes();

  Future<void> _export(String id) async {
    try {
      final file = await _service.exportGpx(id);

      await SharePlus.instance.share(ShareParams(files: [XFile(file.path)]));
    } catch (error) {
      if (!mounted) return;

      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(error.toString())));
    }
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<List<Map<String, Object?>>>(
      future: _future,
      builder: (context, snapshot) {
        if (snapshot.hasError) {
          return Center(child: Text('${snapshot.error}'));
        }

        if (!snapshot.hasData) {
          return const Center(child: CircularProgressIndicator());
        }

        final routes = snapshot.data!;

        if (routes.isEmpty) {
          return const Center(child: Text('Sin recorridos registrados'));
        }

        return ListView(
          padding: const EdgeInsets.all(16),
          children: [
            for (final route in routes)
              Card(
                child: ListTile(
                  leading: const Icon(Icons.route),
                  title: Text('${route['name']}'),
                  subtitle: Text(
                    '${((route['distance_m'] as num) / 1000).toStringAsFixed(3)} km'
                    ' · ${TimeFormatter.format(route['duration_ms'] as int)}',
                  ),
                  trailing: IconButton(
                    tooltip: 'Exportar GPX',
                    icon: const Icon(Icons.download),
                    onPressed: () => _export(route['id'] as String),
                  ),
                ),
              ),
          ],
        );
      },
    );
  }
}
