import 'dart:async';
import 'dart:convert';

import 'package:material_ui/material_ui.dart';
import 'package:go_router/go_router.dart';

import '../routes/services/route_service.dart';
import 'field_sync.dart';

class FieldScreen extends StatefulWidget {
  const FieldScreen({super.key});

  @override
  State<FieldScreen> createState() => _FieldScreenState();
}

class _FieldScreenState extends State<FieldScreen> {
  final _sync = FieldSync.instance;
  final _address = TextEditingController();
  final _token = TextEditingController();
  final _pin = TextEditingController();
  Map<String, dynamic>? _config;
  List<Map<String, Object?>> _rows = [];
  Timer? _timer;
  bool _busy = false;
  bool _loading = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    unawaited(_load());
    _timer = Timer.periodic(const Duration(seconds: 2), (_) {
      if (!_busy) unawaited(_load());
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    _address.dispose();
    _token.dispose();
    _pin.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    if (_loading) return;
    _loading = true;
    try {
      final config = await _sync.configuration();
      final rows = await _sync.records();
      if (!mounted) return;
      if (config != null && _address.text.isEmpty) {
        _address.text = config['address'] as String;
      }
      if (config != null && _pin.text.isEmpty) {
        _pin.text = config['pin'] as String? ?? '';
      }
      setState(() {
        _config = config;
        _rows = rows;
      });
    } catch (err) {
      if (mounted) setState(() => _error = err.toString());
    } finally {
      _loading = false;
    }
  }

  Future<void> _run(Future<void> Function() action) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
      await _load();
    } catch (err) {
      if (mounted) setState(() => _error = err.toString());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _pickRoute() async {
    final routes = (await RouteService().getRoutes())
        .where((r) => r['status'] == 'finished')
        .toList();
    if (!mounted) return;
    final id = await showDialog<String>(
      context: context,
      builder: (ctx) => SimpleDialog(
        title: const Text('Recorrido de esta prueba'),
        children: [
          if (routes.isEmpty)
            const Padding(
              padding: EdgeInsets.all(16),
              child: Text('Todavia no hay recorridos terminados'),
            ),
          for (final route in routes)
            SimpleDialogOption(
              onPressed: () => Navigator.pop(ctx, route['id'] as String),
              child: Text(route['name'] as String),
            ),
        ],
      ),
    );
    if (id != null && mounted) {
      if (!await _sync.queueRoute(id)) {
        throw StateError('Ya hay un recorrido en la cola');
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final config = _config;
    final points = config?['checkpoints'] as List? ?? [];
    final passes = <String, Map<String, Object?>>{
      for (final row in _rows.where((r) => r['kind'] == 'pass'))
        (jsonDecode(row['payload'] as String) as Map)['checkpoint_id']
                as String:
            row,
    };
    final pending = _rows.where((r) => r['state'] == 'pending').length;
    final mapped = config?['route_id'] != null;
    final active = config?['race_status'] == 'active';
    final role = config?['role'] == 'telefono' ? 'Celular' : 'Tablet';
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const Text(
          'Núcleo y checkpoints',
          style: TextStyle(fontSize: 26, fontWeight: FontWeight.bold),
        ),
        const Text('Operación inicial · Participante de prueba 001'),
        const SizedBox(height: 20),
        if (config == null) ...[
          const Text('Vincula el dispositivo antes de salir de la red Wi-Fi.'),
          TextField(
            controller: _address,
            decoration: const InputDecoration(
              labelText: 'https://IP-DE-LA-DELL:8021',
            ),
          ),
          TextField(
            controller: _token,
            obscureText: true,
            decoration: const InputDecoration(
              labelText: 'Código de vinculación',
            ),
          ),
          TextField(
            controller: _pin,
            decoration: const InputDecoration(
              labelText: 'Huella SHA-256 del núcleo',
            ),
          ),
          const SizedBox(height: 12),
          FilledButton(
            onPressed: _busy
                ? null
                : () => _run(
                    () => _sync.pair(_address.text, _token.text, _pin.text),
                  ),
            child: const Text('VINCULAR'),
          ),
        ] else ...[
          Text(
            '$role · Estación portátil',
            style: const TextStyle(fontSize: 20),
          ),
          Text(
            'Pendientes: $pending  |  Confirmados: ${_rows.length - pending}',
          ),
          const SizedBox(height: 16),
          OutlinedButton.icon(
            onPressed: _busy ? null : () => _run(_sync.refresh),
            icon: const Icon(Icons.download),
            label: const Text('DESCARGAR RUTA Y CARRERA'),
          ),
          if (!mapped) ...[
            const Text(
              'Primero graba la ruta GPS y marca de 3 a 5 puntos, contando salida y meta. Cuando se sincronice, descarga la configuración en los dos dispositivos.',
            ),
            FilledButton.icon(
              onPressed: _busy ? null : () => context.go('/routes'),
              icon: const Icon(Icons.route),
              label: const Text('REGISTRAR RECORRIDO'),
            ),
            OutlinedButton(
              onPressed: _busy || _rows.any((r) => r['kind'] == 'route')
                  ? null
                  : () => _run(_pickRoute),
              child: const Text('ENVIAR RECORRIDO GUARDADO'),
            ),
          ] else ...[
            Text('Ruta configurada · ${points.length} checkpoints'),
            if (!active)
              const Text(
                'La carrera debe iniciarse en la Dell. Luego descarga nuevamente la configuración antes de salir sin conexión.',
              ),
            for (final item in points)
              Builder(
                builder: (context) {
                  final point = item as Map;
                  final id = point['id'] as String;
                  final record = passes[id];
                  return Card(
                    child: ListTile(
                      leading: Icon(
                        record != null
                            ? Icons.check_circle
                            : Icons.flag_outlined,
                      ),
                      title: Text(point['name'] as String),
                      subtitle: Text(
                        record == null
                            ? 'Sin paso registrado en este dispositivo'
                            : record['state'] == 'confirmed'
                            ? 'Confirmado por la Dell'
                            : 'Guardado offline',
                      ),
                      trailing: record == null && active
                          ? FilledButton(
                              onPressed: _busy
                                  ? null
                                  : () => _run(() => _sync.markPass(id)),
                              child: const Text('YA PASÉ'),
                            )
                          : null,
                    ),
                  );
                },
              ),
            Text('Pasos registrados aquí: ${passes.length}/${points.length}'),
          ],
          const SizedBox(height: 12),
          OutlinedButton(
            onPressed: _busy ? null : () => _run(_sync.sync),
            child: const Text('SINCRONIZAR AHORA'),
          ),
          const Text(
            'Reintento automatico al abrir la aplicacion y cada 8 segundos mientras esta activa.',
          ),
          ExpansionTile(
            title: const Text('Cambiar IP de la Dell'),
            children: [
              TextField(
                controller: _address,
                decoration: const InputDecoration(
                  labelText: 'Dirección del núcleo',
                ),
              ),
              TextField(
                controller: _pin,
                decoration: const InputDecoration(
                  labelText: 'Huella SHA-256 del núcleo',
                ),
              ),
              OutlinedButton(
                onPressed: _busy
                    ? null
                    : () => _run(
                        () => _sync.pair(
                          _address.text,
                          config['token'] as String,
                          _pin.text,
                        ),
                      ),
                child: const Text('ACTUALIZAR DIRECCION'),
              ),
            ],
          ),
          const SizedBox(height: 12),
          for (final row in _rows)
            Card(
              child: ListTile(
                title: Text(row['label'] as String),
                subtitle: Text(
                  row['state'] == 'confirmed'
                      ? 'Confirmado por la Dell'
                      : 'Guardado offline · pendiente${row['error'] == null ? '' : '\n${row['error']}'}',
                ),
                trailing: Icon(
                  row['state'] == 'confirmed'
                      ? Icons.cloud_done
                      : Icons.cloud_off,
                ),
                onTap: () {
                  final data = jsonDecode(row['payload'] as String) as Map;
                  ScaffoldMessenger.of(context).showSnackBar(
                    SnackBar(
                      content: Text(
                        'Hora: ${data['captured_at'] ?? data['finished_at']}',
                      ),
                    ),
                  );
                },
              ),
            ),
        ],
        if (_busy) const LinearProgressIndicator(),
        if (_error != null)
          Text(_error!, style: const TextStyle(color: Colors.orange)),
      ],
    );
  }
}
