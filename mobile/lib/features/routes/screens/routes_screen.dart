import '../../field/field_sync.dart';
import '../services/gps_calibration_service.dart';
import '../services/gps_signal_monitor.dart';
import '../services/gps_diagnostics_service.dart';
import 'route_summary_screen.dart';
import '../../../core/state/recording_state.dart';
import '../services/running_stats.dart';
import '../widgets/elevation_profile.dart';
import '../services/route_metrics_service.dart';
import '../widgets/route_preview.dart';

import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:geolocator/geolocator.dart';
import 'package:share_plus/share_plus.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/utils/time_formatter.dart';
import '../services/route_service.dart';

class RoutesScreen extends StatefulWidget {
  const RoutesScreen({super.key});

  @override
  State<RoutesScreen> createState() => _RoutesScreenState();
}

class _RoutesScreenState extends State<RoutesScreen> {
  final _service = RouteService();
  final _diagnostics = GpsDiagnosticsService();
  final _calibration = GpsCalibrationService();
  final _signal = GpsSignalMonitor();

  bool _calibrating = false;

  int _receivedSamples = 0;

  final _metrics = RouteMetricsService();

  List<Map<String, Object?>> _points = [];
  double _positive = 0;
  double _negative = 0;
  int _checkpointCount = 0;

  final _name = TextEditingController();
  final _watch = Stopwatch();

  StreamSubscription<Position>? _subscription;
  Future<void> _pending = Future.value();
  Timer? _timer;

  String? _routeId;
  Position? _position;

  double _distance = 0;
  bool _busy = false;

  List<Map<String, Object?>> _routes = [];

  @override
  void initState() {
    super.initState();
    _load();

    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted && _routeId != null) {
        setState(() {});
      }
    });
  }

  Future<void> _load() async {
    try {
      final routes = await _service.getRoutes();

      if (mounted) {
        setState(() => _routes = routes);
      }
    } catch (error) {
      _message(error.toString());
    }
  }

  void _message(String message) {
    if (!mounted) return;

    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _start() async {
    if (_busy || _routeId != null) return;

    setState(() => _busy = true);

    try {
      await _service.checkPermissions();

      if (!mounted) return;

      setState(() => _calibrating = true);

      final initialPosition = await _calibration.calibrate();

      if (!mounted) return;

      setState(() {
        _calibrating = false;
        _position = initialPosition;
      });

      final name = _name.text.trim().isEmpty
          ? 'Recorrido ${DateTime.now().toIso8601String()}'
          : _name.text.trim();

      final id = await _service.createRoute(name);

      if (!mounted) {
        await _service.finishRoute(id);
        return;
      }

      setState(() {
        _routeId = id;
        routeRecording.value = true;
        _points = [];
        _positive = 0;
        _negative = 0;
        _checkpointCount = 0;
        _receivedSamples = 0;
        _signal.reset();

        _distance = 0;
        _position = initialPosition;
      });

      _watch
        ..reset()
        ..start();

      _subscription =
          Geolocator.getPositionStream(
            locationSettings: AndroidSettings(
              accuracy: LocationAccuracy.high,
              distanceFilter: 0,
              intervalDuration: const Duration(seconds: 2),
              foregroundNotificationConfig: const ForegroundNotificationConfig(
                notificationTitle: 'Run Next GPS activo',
                notificationText: 'Registrando recorrido',
                enableWakeLock: true,
                setOngoing: true,
              ),
            ),
          ).listen(
            (position) {
              final received = DateTime.now();
              final receivedAt = received.millisecondsSinceEpoch;

              _signal.register(received);

              // Guardamos los puntos en orden, sin escrituras simultaneas.
              _pending = _pending.then((_) async {
                try {
                  final diagnosticId = await _diagnostics.register(
                    id,
                    position,
                    receivedAt,
                  );

                  final distance = await _service.savePoint(
                    id,
                    position,
                    diagnosticId: diagnosticId,
                  );

                  final points = await _service.getPoints(id);
                  final elevation = RouteMetricsService.elevation(points);

                  if (mounted) {
                    setState(() {
                      _points = points;
                      _receivedSamples++;

                      _positive = elevation.$1;
                      _negative = elevation.$2;
                      _position = position;

                      _distance = distance;
                    });
                  }
                } catch (error) {
                  _message(error.toString());
                }
              });
            },
            onError: (Object error) {
              _message('Error GPS: $error');
            },
          );
    } on TimeoutException {
      _message('GPS sin precision suficiente. Intenta en un espacio abierto.');
    } catch (error) {
      _message(error.toString());
    } finally {
      if (mounted) {
        setState(() {
          _busy = false;
          _calibrating = false;
        });
      }
    }
  }

  Future<void> _stop() async {
    final id = _routeId;

    if (id == null || _busy) return;

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Finalizar recorrido'),
        content: const Text(
          'Se guardaran las coordenadas y estadisticas registradas.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('CONTINUAR CORRIENDO'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('FINALIZAR'),
          ),
        ],
      ),
    );

    if (!mounted || confirmed != true || _busy) return;

    setState(() => _busy = true);

    try {
      await _subscription?.cancel();
      _subscription = null;

      await _pending;
      _watch.stop();

      await _service.finishRoute(id);

      if (!mounted) return;

      setState(() => _routeId = null);
      routeRecording.value = false;

      await _load();

      _message('Recorrido guardado correctamente');
      try {
        final queued = await FieldSync.instance.queueRoute(id);
        if (queued) _message('GPS guardado en la cola de sincronizacion');
      } catch (error) {
        _message('GPS guardado localmente. Cola: $error');
      }
    } catch (error) {
      _message(error.toString());
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  Future<void> _markCheckpoint() async {
    final id = _routeId;
    final position = _position;

    if (id == null || position == null || _busy) {
      _message('Esperando ubicacion GPS');
      return;
    }

    setState(() => _busy = true);

    try {
      await _metrics.addCheckpoint(
        routeId: id,
        position: position,
        distance: _distance,
      );

      final checkpoints = await _metrics.getCheckpoints(id);

      if (!mounted) return;

      setState(() {
        _checkpointCount = checkpoints.length;
      });

      _message('Checkpoint $_checkpointCount guardado');
    } catch (error) {
      _message(error.toString());
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  Future<void> _export(String id) async {
    try {
      final file = await _service.exportGpx(id);

      await SharePlus.instance.share(
        ShareParams(files: [XFile(file.path)], subject: 'Recorrido Run Next'),
      );
    } catch (error) {
      _message(error.toString());
    }
  }

  Future<void> _closeRecording() async {
    await _subscription?.cancel();
    await _pending;

    final id = _routeId;

    if (id != null) {
      await _service.finishRoute(id);
    }
  }

  @override
  void dispose() {
    routeRecording.value = false;
    _timer?.cancel();
    _watch.stop();
    unawaited(_closeRecording().catchError((Object _) {}));
    _name.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final recording = _routeId != null;
    final signal = _signal.status(DateTime.now());

    final signalLabel = switch (signal) {
      GpsSignal.waiting => 'Esperando GPS',
      GpsSignal.stable => 'GPS estable',
      GpsSignal.delayed => 'GPS con retraso',
      GpsSignal.interrupted => 'GPS interrumpido',
    };

    final signalColor = switch (signal) {
      GpsSignal.waiting => Colors.grey,
      GpsSignal.stable => Colors.green,
      GpsSignal.delayed => Colors.orange,
      GpsSignal.interrupted => Colors.red,
    };

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const Text(
          'Recorridos GPS',
          style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold),
        ),
        const SizedBox(height: 16),
        TextField(
          controller: _name,
          enabled: !recording && !_busy,
          decoration: const InputDecoration(
            labelText: 'Nombre del recorrido',
            prefixIcon: Icon(Icons.route),
          ),
        ),
        const SizedBox(height: 16),
        Container(
          padding: const EdgeInsets.all(24),
          decoration: BoxDecoration(
            color: AppTheme.surface,
            borderRadius: BorderRadius.circular(20),
          ),
          child: Column(
            children: [
              Text(
                _calibrating
                    ? 'CALIBRANDO GPS'
                    : recording
                    ? 'REGISTRANDO GPS'
                    : 'GPS LISTO',

                style: const TextStyle(
                  color: AppTheme.primary,
                  letterSpacing: 2,
                ),
              ),
              const SizedBox(height: 16),
              Text(
                (_distance / 1000).toStringAsFixed(3),
                style: const TextStyle(
                  fontSize: 52,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const Text('KILOMETROS'),
              const SizedBox(height: 20),
              Text(
                TimeFormatter.format(_watch.elapsedMilliseconds),
                style: const TextStyle(fontSize: 28),
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        Row(
          children: [
            Expanded(
              child: _metric(
                'Altitud',
                '${(_position?.altitude ?? 0).toStringAsFixed(1)} m',
              ),
            ),
            Expanded(
              child: _metric(
                'Velocidad',
                '${((recording ? (_position?.speed ?? 0) : 0) * 3.6).toStringAsFixed(1)} km/h',
              ),
            ),
          ],
        ),
        Row(
          children: [
            Expanded(
              child: _metric(
                'Precision GPS',
                _position == null
                    ? '--'
                    : '${_position!.accuracy.toStringAsFixed(1)} m',
              ),
            ),
            Expanded(
              child: _metric('Estado', recording ? 'Grabando' : 'Detenido'),
            ),
          ],
        ),
        const SizedBox(height: 16),

        Row(
          children: [
            Expanded(child: _metric('Muestras recibidas', '$_receivedSamples')),
            Expanded(child: _metric('Puntos aceptados', '${_points.length}')),
          ],
        ),

        if (_calibrating) const LinearProgressIndicator(),

        if (recording)
          Card(
            child: ListTile(
              leading: Icon(Icons.gps_fixed, color: signalColor),
              title: Text(signalLabel, style: TextStyle(color: signalColor)),
              subtitle: Text(
                'Ultima muestra: ${_signal.secondsWithoutSignal(DateTime.now())} s',
              ),
            ),
          ),

        Row(
          children: [
            Expanded(
              child: _metric('Interrupciones', '${_signal.interruptions}'),
            ),
            Expanded(
              child: _metric(
                'Mayor intervalo',
                '${(_signal.maximumGapMs / 1000).toStringAsFixed(1)} s',
              ),
            ),
          ],
        ),

        RoutePreview(points: _points),
        const SizedBox(height: 12),
        Row(
          children: [
            Expanded(
              child: _metric(
                'Ritmo promedio',
                '${RunningStats.pace(_distance, _watch.elapsedMilliseconds)} /km',
              ),
            ),
            Expanded(
              child: _metric(
                'Vel. promedio',
                '${RunningStats.averageSpeed(_distance, _watch.elapsedMilliseconds).toStringAsFixed(1)} km/h',
              ),
            ),
          ],
        ),
        _metric(
          'Velocidad maxima GPS',
          '${RunningStats.maxSpeed(_points).toStringAsFixed(1)} km/h',
        ),
        const SizedBox(height: 12),
        ElevationProfile(points: _points),

        const SizedBox(height: 12),
        Row(
          children: [
            Expanded(
              child: _metric(
                'Desnivel positivo',
                '+${_positive.toStringAsFixed(0)} m',
              ),
            ),
            Expanded(
              child: _metric(
                'Desnivel negativo',
                '-${_negative.toStringAsFixed(0)} m',
              ),
            ),
          ],
        ),
        if (recording) ...[
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: _busy ? null : _markCheckpoint,
            icon: const Icon(Icons.flag),
            label: Text('MARCAR CHECKPOINT ($_checkpointCount)'),
          ),
          const SizedBox(height: 12),
        ],
        if (recording)
          FilledButton.icon(
            onPressed: _busy ? null : _stop,
            icon: const Icon(Icons.stop),
            label: const Text('FINALIZAR RECORRIDO'),
          )
        else
          FilledButton.icon(
            onPressed: _busy ? null : _start,
            icon: const Icon(Icons.play_arrow),
            label: const Text('INICIAR RECORRIDO'),
          ),
        const SizedBox(height: 24),
        const Text(
          'Historial de recorridos',
          style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
        ),
        const SizedBox(height: 12),
        if (_routes.isEmpty) const Text('Todavia no hay recorridos guardados'),
        for (final route in _routes)
          Card(
            child: ListTile(
              leading: const Icon(Icons.route),
              title: Text('${route['name']}'),
              onTap: recording
                  ? null
                  : () {
                      Navigator.of(context).push(
                        MaterialPageRoute(
                          builder: (_) => RouteSummaryScreen(route: route),
                        ),
                      );
                    },

              subtitle: Text(
                '${((route['distance_m'] as num) / 1000).toStringAsFixed(3)} km'
                ' · ${route['status'] == 'finished' ? 'Finalizado' : 'Incompleto'}',
              ),
              trailing: IconButton(
                tooltip: 'Exportar GPX',
                icon: const Icon(Icons.share),
                onPressed: () => _export(route['id'] as String),
              ),
            ),
          ),
      ],
    );
  }

  Widget _metric(String label, String value) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            Text(
              value,
              style: const TextStyle(
                color: AppTheme.primary,
                fontSize: 20,
                fontWeight: FontWeight.bold,
              ),
            ),
            Text(label),
          ],
        ),
      ),
    );
  }
}
