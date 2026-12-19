import '../../../core/services/native_service.dart';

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
      await NativeService.keepScreenOn(true);

      if (!mounted) return;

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
        _distance = 0;
        _position = null;
      });

      _watch
        ..reset()
        ..start();

      _subscription =
          Geolocator.getPositionStream(
            locationSettings: const LocationSettings(
              accuracy: LocationAccuracy.high,
              distanceFilter: 3,
            ),
          ).listen(
            (position) {
              // Guardamos los puntos en orden, sin escrituras simultaneas.
              _pending = _pending.then((_) async {
                try {
                  final distance = await _service.savePoint(id, position);

                  if (mounted) {
                    setState(() {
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
    } catch (error) {
      if (_routeId == null) {
        await NativeService.keepScreenOn(false).catchError((Object _) {});
      }
      _message(error.toString());
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  Future<void> _stop() async {
    final id = _routeId;

    if (id == null || _busy) return;

    setState(() => _busy = true);

    try {
      await _subscription?.cancel();
      _subscription = null;

      await _pending;
      _watch.stop();
      await NativeService.keepScreenOn(false);

      await _service.finishRoute(id);

      if (!mounted) return;

      setState(() => _routeId = null);

      await _load();

      _message('Recorrido guardado correctamente');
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
    await NativeService.keepScreenOn(false).catchError((Object _) {});
    await _subscription?.cancel();
    await _pending;

    final id = _routeId;

    if (id != null) {
      await _service.finishRoute(id);
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    _watch.stop();
    unawaited(_closeRecording().catchError((Object _) {}));
    _name.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final recording = _routeId != null;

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
                recording ? 'REGISTRANDO GPS' : 'GPS LISTO',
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
                '${((_position?.speed ?? 0) * 3.6).toStringAsFixed(1)} km/h',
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
