import 'package:share_plus/share_plus.dart';

import '../services/gps_diagnostics_service.dart';

import 'package:material_ui/material_ui.dart';

import '../../../core/utils/time_formatter.dart';
import '../services/route_service.dart';
import '../services/route_metrics_service.dart';
import '../services/running_stats.dart';
import '../widgets/route_preview.dart';
import '../widgets/elevation_profile.dart';

class RouteSummaryScreen extends StatefulWidget {
  final Map<String, Object?> route;

  const RouteSummaryScreen({super.key, required this.route});

  @override
  State<RouteSummaryScreen> createState() => _RouteSummaryScreenState();
}

class _RouteSummaryScreenState extends State<RouteSummaryScreen> {
  late final Future<List<List<Map<String, Object?>>>> _data;

  @override
  void initState() {
    super.initState();

    final id = widget.route['id'] as String;

    _data = Future.wait([
      RouteService().getPoints(id),
      RouteMetricsService().getCheckpoints(id),
    ]);
  }

  @override
  Widget build(BuildContext context) {
    final distance = (widget.route['distance_m'] as num).toDouble();

    final duration = (widget.route['duration_ms'] as num).toInt();

    return Scaffold(
      appBar: AppBar(
        actions: [
          IconButton(
            tooltip: 'Exportar diagnostico GPS',
            icon: const Icon(Icons.bug_report_outlined),
            onPressed: () async {
              try {
                final file = await GpsDiagnosticsService().exportJson(
                  widget.route['id'] as String,
                );

                await SharePlus.instance.share(
                  ShareParams(
                    files: [XFile(file.path)],
                    subject: 'Diagnostico GPS Run Next',
                  ),
                );
              } catch (error) {
                if (!context.mounted) return;

                ScaffoldMessenger.of(context)
                    .showSnackBar(SnackBar(content: Text(error.toString())));
              }
            },
          ),
        ],
        title: const Text('Resumen del recorrido'),
      ),
      body: FutureBuilder<List<List<Map<String, Object?>>>>(
        future: _data,
        builder: (context, snapshot) {
          if (snapshot.hasError) {
            return Center(child: Text('Error: ${snapshot.error}'));
          }

          if (!snapshot.hasData) {
            return const Center(child: CircularProgressIndicator());
          }

          final points = snapshot.data![0];
          final checkpoints = snapshot.data![1];

          final elevation = RouteMetricsService.elevation(points);

          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Text(
                '${widget.route['name']}',
                style: const TextStyle(
                  fontSize: 26,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 16),
              _stat(
                'Distancia total',
                '${(distance / 1000).toStringAsFixed(3)} km',
              ),
              _stat('Duracion', TimeFormatter.format(duration)),
              _stat(
                'Ritmo promedio',
                '${RunningStats.pace(distance, duration)} /km',
              ),
              _stat(
                'Velocidad promedio',
                '${RunningStats.averageSpeed(distance, duration).toStringAsFixed(1)} km/h',
              ),
              _stat(
                'Velocidad maxima GPS',
                '${RunningStats.maxSpeed(points).toStringAsFixed(1)} km/h',
              ),
              _stat('Desnivel positivo', '+${elevation.$1.round()} m'),
              _stat('Desnivel negativo', '-${elevation.$2.round()} m'),
              _stat('Coordenadas guardadas', '${points.length}'),
              const SizedBox(height: 16),
              RoutePreview(points: points),
              const SizedBox(height: 16),
              ElevationProfile(points: points),
              const SizedBox(height: 16),
              Text(
                'Checkpoints (${checkpoints.length})',
                style: const TextStyle(
                  fontSize: 22,
                  fontWeight: FontWeight.bold,
                ),
              ),
              for (final checkpoint in checkpoints)
                Card(
                  child: ListTile(
                    leading: const Icon(Icons.flag),
                    title: Text('${checkpoint['name']}'),
                    subtitle: Text(
                      'Lat: ${checkpoint['latitude']}\n'
                      'Lon: ${checkpoint['longitude']}\n'
                      'Altitud: ${checkpoint['altitude']} m',
                    ),
                    trailing: Text(
                      '${((checkpoint['distance_m'] as num) / 1000).toStringAsFixed(2)} km',
                    ),
                  ),
                ),
            ],
          );
        },
      ),
    );
  }

  Widget _stat(String label, String value) {
    return Card(
      child: ListTile(
        title: Text(label),
        trailing: Text(
          value,
          style: const TextStyle(
            color: Color(0xFFB5F536),
            fontWeight: FontWeight.bold,
            fontSize: 17,
          ),
        ),
      ),
    );
  }
}
