import 'dart:async';
import 'dart:convert';

import 'package:material_ui/material_ui.dart';

import 'station_capture.dart';
import 'station_sync.dart';

class StationScreen extends StatefulWidget {
  const StationScreen({super.key});

  @override
  State<StationScreen> createState() => _StationScreenState();
}

class _StationScreenState extends State<StationScreen> {
  final _sync = StationSync.instance;
  final _address = TextEditingController();
  final _pin = TextEditingController();
  final _code = TextEditingController();
  final _name = TextEditingController(text: 'Estación de carrera');
  String _type = 'mobile';
  String _bib = '';
  String? _draft;
  String? _error;
  String? _notice;
  Map<String, dynamic>? _config;
  List<Map<String, Object?>> _rows = [];
  Timer? _timer;
  bool _busy = false;
  bool _loading = false;

  @override
  void initState() {
    super.initState();
    unawaited(_load());
    _timer = Timer.periodic(const Duration(seconds: 2), (_) {
      if (!_busy) {
        unawaited(_load());
      }
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    _address.dispose();
    _pin.dispose();
    _code.dispose();
    _name.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    if (_loading) {
      return;
    }
    _loading = true;
    try {
      final config = await _sync.configuration();
      final rows = await _sync.records();
      if (!mounted) {
        return;
      }
      if (_address.text.isEmpty && config != null) {
        _address.text = config['address'] as String;
      }
      if (_pin.text.isEmpty && config != null) {
        _pin.text = config['pin'] as String;
      }
      setState(() {
        _config = config;
        _rows = rows;
      });
    } catch (error) {
      if (mounted) {
        setState(() => _error = error.toString());
      }
    } finally {
      _loading = false;
    }
  }

  Future<void> _run(Future<void> Function() action, String notice) async {
    if (_busy) {
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
      _notice = null;
    });
    try {
      await action();
      await _load();
      if (mounted) {
        setState(() => _notice = notice);
      }
    } catch (error) {
      if (mounted) {
        setState(() => _error = error.toString());
      }
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  void _digit(String value) {
    if (_busy) {
      return;
    }
    setState(() {
      if (value == 'C') {
        _bib = '';
      } else if (value == '⌫') {
        if (_bib.isNotEmpty) {
          _bib = _bib.substring(0, _bib.length - 1);
        }
      } else if (_bib.length < 9) {
        _bib += value;
      }
    });
  }

  Future<void> _saveBib() async {
    // La marca temporal se toma al pulsar el botón, antes de esperar SQLite.
    final instant = DateTime.now().toUtc();
    final selected = _draft;
    await _run(
      () async {
        final bib = StationCapture.parseBib(_bib);
        if (selected == null) {
          await _sync.capture(instant: instant, bib: bib);
        } else {
          await _sync.identify(selected, bib);
        }
        if (!mounted) {
          return;
        }
        setState(() {
          _bib = '';
          _draft = null;
        });
      },
      selected == null
          ? 'Paso guardado en el dispositivo'
          : 'Dorsal asignado a la marca original',
    );
  }

  Future<void> _mark() async {
    final instant = DateTime.now().toUtc();
    await _run(
      () => _sync.capture(instant: instant),
      'Cruce marcado. Puedes identificar el dorsal después.',
    );
  }

  Future<void> _pair() async {
    await _run(() async {
      await _sync.pair(
        address: _address.text,
        pin: _pin.text,
        code: _code.text,
        name: _name.text,
        type: _type,
      );
      if (mounted) {
        _code.clear();
      }
    }, 'Asignación descargada');
  }

  String _shortTime(Object? value) {
    if (value is! String) {
      return '';
    }
    final time = DateTime.tryParse(value)?.toLocal();
    if (time == null) {
      return '';
    }
    String pad(int x, int digits) => x.toString().padLeft(digits, '0');
    return '${pad(time.hour, 2)}:${pad(time.minute, 2)}:${pad(time.second, 2)}.${pad(time.millisecond, 3)}';
  }

  Map<String, dynamic> _payload(Map<String, Object?> row) =>
      Map<String, dynamic>.from(jsonDecode(row['payload'] as String) as Map);

  Widget _form() => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      TextField(
        controller: _address,
        decoration: const InputDecoration(
          labelText: 'https://IP-DE-LA-DELL:8021',
        ),
      ),
      const SizedBox(height: 8),
      TextField(
        controller: _pin,
        decoration: const InputDecoration(
          labelText: 'Huella SHA-256 del núcleo',
        ),
      ),
      const SizedBox(height: 8),
      if (_config != null)
        OutlinedButton(
          onPressed: _busy
              ? null
              : () => _run(
                  () => _sync.refresh(address: _address.text),
                  'Configuración actualizada',
                ),
          child: const Text('ACTUALIZAR DIRECCIÓN / DESCARGAR'),
        ),
      TextField(
        controller: _name,
        decoration: const InputDecoration(labelText: 'Nombre de la estación'),
      ),
      const SizedBox(height: 8),
      Wrap(
        spacing: 8,
        children: [
          for (final item in const {
            'mobile': 'Celular',
            'tablet': 'Tablet',
            'station': 'Estación',
          }.entries)
            ChoiceChip(
              label: Text(item.value),
              selected: _type == item.key,
              onSelected: _busy
                  ? null
                  : (_) => setState(() => _type = item.key),
            ),
        ],
      ),
      const SizedBox(height: 8),
      TextField(
        controller: _code,
        obscureText: true,
        decoration: const InputDecoration(
          labelText: 'Código único de asignación',
        ),
      ),
      const SizedBox(height: 8),
      FilledButton(
        onPressed: _busy ? null : _pair,
        child: const Text('VINCULAR / ASIGNAR'),
      ),
    ],
  );

  @override
  Widget build(BuildContext context) {
    final config = _config;
    final assignment = (config?['assignment'] as Map?)?.cast<String, dynamic>();
    final active =
        ['pending', 'active'].contains(assignment?['race_status']) &&
        assignment?['checkpoint_active'] == true &&
        ['manual', 'hybrid'].contains(assignment?['capture_mode']);
    final drafts = _rows.where((row) => row['state'] == 'draft').toList();
    final pending = _rows.where((row) => row['state'] == 'pending').length;
    final confirmed = _rows.where((row) => row['state'] == 'confirmed').length;
    final reviews = _rows.where((row) => row['state'] == 'review').length;
    final numeric = int.tryParse(_bib);
    final category = (assignment != null && numeric != null && _draft == null)
        ? StationCapture.category(assignment, numeric)
        : null;

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Text(
          assignment?['checkpoint_name'] as String? ?? 'Estaciones de carrera',
          style: const TextStyle(fontSize: 26, fontWeight: FontWeight.bold),
        ),
        if (config != null) ...[
          Text(
            '${config['device_name']} · ${config['device_id']}',
            style: const TextStyle(fontSize: 12),
          ),
          Text(
            assignment == null
                ? 'Sin asignación activa'
                : '${assignment['race_name']} · ${assignment['race_status']}',
          ),
          Text(
            _sync.hasClockEstimate
                ? 'Estimación de reloj disponible · tiempos provisionales'
                : 'Sin calibración reciente · tiempos provisionales',
          ),
          if (assignment?['race_status'] == 'pending')
            const Text(
              'Estación preparada. Registra solo después de la salida oficial; el núcleo validará la hora al sincronizar.',
            ),
          const SizedBox(height: 8),
        ],
        if (config == null)
          _form()
        else ...[
          OutlinedButton(
            onPressed: _busy
                ? null
                : () => _run(() => _sync.refresh(), 'Configuración descargada'),
            child: const Text('DESCARGAR CARRERA'),
          ),
          ExpansionTile(
            title: const Text('Cambiar asignación o conexión'),
            children: [_form()],
          ),
        ],
        const SizedBox(height: 16),
        Text(
          'Sin identificar: ${drafts.length}  ·  Pendientes: $pending  ·  Revisión: $reviews  ·  Confirmados: $confirmed',
        ),
        if (drafts.isNotEmpty) ...[
          const SizedBox(height: 8),
          const Text('Cruces sin dorsal. Selecciona la marca que corresponda.'),
          for (final row in drafts)
            Card(
              child: ListTile(
                leading: Icon(
                  _draft == row['id']
                      ? Icons.check_circle
                      : Icons.timer_outlined,
                ),
                title: Text(
                  '${row['checkpoint_name']} · ${_shortTime(_payload(row)['captured_at'])}',
                ),
                subtitle: Text((row['id'] as String).substring(0, 8)),
                onTap: _busy
                    ? null
                    : () => setState(() {
                        _draft = row['id'] as String;
                        _bib = '';
                      }),
              ),
            ),
        ],
        if (active || _draft != null) ...[
          const SizedBox(height: 12),
          if (_draft != null)
            OutlinedButton(
              onPressed: _busy ? null : () => setState(() => _draft = null),
              child: const Text('CANCELAR SELECCIÓN (conserva la marca)'),
            )
          else
            FilledButton.icon(
              onPressed: _busy ? null : _mark,
              icon: const Icon(Icons.flag),
              label: const Text('MARCAR CRUCE SIN DORSAL'),
            ),
          const SizedBox(height: 8),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                children: [
                  Text(
                    _draft == null
                        ? 'Dorsal al cruzar'
                        : 'Identificar marca guardada',
                  ),
                  Text(
                    _bib.isEmpty ? '—' : _bib,
                    style: const TextStyle(
                      fontSize: 44,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  if (numeric != null && _draft == null)
                    Text(category ?? 'Categoría sin resolver'),
                ],
              ),
            ),
          ),
          GridView.count(
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            crossAxisCount: 3,
            mainAxisSpacing: 6,
            crossAxisSpacing: 6,
            childAspectRatio: 2.2,
            children: [
              for (final key in const [
                '1',
                '2',
                '3',
                '4',
                '5',
                '6',
                '7',
                '8',
                '9',
                'C',
                '0',
                '⌫',
              ])
                OutlinedButton(
                  onPressed: _busy ? null : () => _digit(key),
                  child: Text(key, style: const TextStyle(fontSize: 23)),
                ),
            ],
          ),
          const SizedBox(height: 8),
          FilledButton(
            onPressed: _busy || _bib.isEmpty ? null : _saveBib,
            child: Text(_draft == null ? 'REGISTRAR PASO' : 'ASIGNAR DORSAL'),
          ),
        ],
        const SizedBox(height: 12),
        OutlinedButton(
          onPressed: _busy || config == null
              ? null
              : () => _run(
                  _sync.retryAndSync,
                  'Revisa las confirmaciones y los pendientes',
                ),
          child: const Text('SINCRONIZAR AHORA'),
        ),
        if (_busy) const LinearProgressIndicator(),
        if (_error != null)
          Text(_error!, style: const TextStyle(color: Colors.orange)),
        if (_notice != null) Text(_notice!),
        const SizedBox(height: 12),
        for (final row
            in _rows.reversed.where((r) => r['state'] != 'draft').take(30))
          Card(
            child: ListTile(
              leading: Icon(
                row['state'] == 'confirmed'
                    ? Icons.cloud_done
                    : Icons.cloud_off,
              ),
              title: Text(
                '#${_payload(row)['bib']} · ${row['checkpoint_name']}',
              ),
              subtitle: Text(
                '${_shortTime(_payload(row)['captured_at'])} · '
                '${row['state'] == 'confirmed'
                    ? 'Confirmado'
                    : row['state'] == 'review'
                    ? 'Requiere revisión'
                    : 'Pendiente'}'
                '${row['error'] == null ? '' : '\n${row['error']}'}',
              ),
            ),
          ),
      ],
    );
  }
}
