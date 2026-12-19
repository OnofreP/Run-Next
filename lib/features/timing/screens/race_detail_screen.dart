import 'results_screen.dart';

import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/utils/time_formatter.dart';
import '../services/race_service.dart';

class RaceDetailScreen extends StatefulWidget {
  final String raceId;

  const RaceDetailScreen({super.key, required this.raceId});

  @override
  State<RaceDetailScreen> createState() => _RaceDetailScreenState();
}

class _RaceDetailScreenState extends State<RaceDetailScreen> {
  final _service = RaceService();
  final _bibController = TextEditingController();

  Map<String, Object?>? _race;

  List<Map<String, Object?>> _runners = [];
  List<Map<String, Object?>> _checkpoints = [];
  List<Map<String, Object?>> _results = [];

  String? _checkpointId;
  String? _error;

  Timer? _timer;
  bool _busy = false;

  @override
  void initState() {
    super.initState();

    _load();

    // Actualizamos la vista sin modificar la hora de salida.
    _timer = Timer.periodic(const Duration(milliseconds: 100), (_) {
      if (mounted && _race?['status'] == 'active') {
        setState(() {});
      }
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    _bibController.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final races = await _service.getRaces();
      final runners = await _service.getRunners(widget.raceId);
      final checkpoints = await _service.getCheckpoints(widget.raceId);
      final results = await _service.getResults(widget.raceId);

      if (!mounted) return;

      setState(() {
        _race = races.firstWhere((race) => race['id'] == widget.raceId);

        _runners = runners;
        _checkpoints = checkpoints;
        _results = results;

        _checkpointId ??= checkpoints.isNotEmpty
            ? checkpoints.last['id'] as String
            : null;

        _error = null;
      });
    } catch (error) {
      if (mounted) {
        setState(() => _error = error.toString());
      }
    }
  }

  // Evitamos operaciones dobles mientras se guarda un registro.
  Future<void> _execute(Future<void> Function() action) async {
    if (_busy) return;

    setState(() => _busy = true);

    try {
      await action();
      await _load();
    } catch (error) {
      if (!mounted) return;

      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(error.toString())));
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  int get _elapsed {
    final start = _race?['started_at'] as int?;

    if (start == null) return 0;

    final end =
        _race?['finished_at'] as int? ?? DateTime.now().millisecondsSinceEpoch;

    return end - start;
  }

  Future<void> _registerRunner() async {
    final bib = TextEditingController();
    final name = TextEditingController();
    final category = TextEditingController();

    final result = await showDialog<(String, String, String)>(
      context: context,
      builder: (dialogContext) {
        return AlertDialog(
          title: const Text('Registrar corredor'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextField(
                  controller: bib,
                  decoration: const InputDecoration(labelText: 'Dorsal'),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: name,
                  decoration: const InputDecoration(
                    labelText: 'Nombre completo',
                  ),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: category,
                  decoration: const InputDecoration(labelText: 'Categoria'),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialogContext),
              child: const Text('Cancelar'),
            ),
            FilledButton(
              onPressed: () {
                if (bib.text.trim().isEmpty || name.text.trim().isEmpty) {
                  return;
                }

                Navigator.pop(dialogContext, (
                  bib.text.trim(),
                  name.text.trim(),
                  category.text.trim(),
                ));
              },
              child: const Text('Guardar'),
            ),
          ],
        );
      },
    );

    bib.dispose();
    name.dispose();
    category.dispose();

    if (result == null || !mounted) return;

    await _execute(() async {
      await _service.registerRunner(
        raceId: widget.raceId,
        bib: result.$1,
        name: result.$2,
        category: result.$3,
      );
    });
  }

  Future<void> _recordPass() async {
    final bib = _bibController.text.trim();

    if (bib.isEmpty || _checkpointId == null) return;

    await _execute(() async {
      await _service.recordPass(
        raceId: widget.raceId,
        bib: bib,
        checkpointId: _checkpointId!,
      );

      if (!mounted) return;

      _bibController.clear();

      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text('Dorsal $bib registrado')));
    });
  }

  Future<void> _confirmFinish() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        return AlertDialog(
          title: const Text('Finalizar carrera'),
          content: const Text('Ya no se podran registrar nuevos tiempos.'),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialogContext, false),
              child: const Text('Cancelar'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(dialogContext, true),
              child: const Text('Finalizar'),
            ),
          ],
        );
      },
    );

    if (confirmed == true && mounted) {
      await _execute(() => _service.finishRace(widget.raceId));
    }
  }

  @override
  Widget build(BuildContext context) {
    final race = _race;

    if (_error != null) {
      return Scaffold(
        appBar: AppBar(title: const Text('Carrera')),
        body: Center(child: Text(_error!)),
      );
    }

    if (race == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }

    final status = race['status'] as String;

    final active = status == 'active';
    final pending = status == 'pending';

    final finished = _results
        .where((result) => result['checkpoint_type'] == 'finish')
        .length;

    return Scaffold(
      appBar: AppBar(
        title: Text(race['name'] as String),
        actions: [
          IconButton(
            tooltip: 'Clasificacion general',
            icon: const Icon(Icons.emoji_events),
            onPressed: () {
              Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => ResultsScreen(
                    raceId: widget.raceId,
                    raceName: race['name'] as String,
                  ),
                ),
              );
            },
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Container(
            padding: const EdgeInsets.all(24),
            decoration: BoxDecoration(
              color: AppTheme.surface,
              borderRadius: BorderRadius.circular(20),
            ),
            child: Column(
              children: [
                Text(
                  active
                      ? 'CARRERA EN CURSO'
                      : pending
                      ? 'LISTO PARA INICIAR'
                      : 'CARRERA FINALIZADA',
                  style: const TextStyle(
                    color: AppTheme.primary,
                    letterSpacing: 2,
                  ),
                ),
                const SizedBox(height: 16),
                FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Text(
                    TimeFormatter.format(_elapsed),
                    style: const TextStyle(
                      fontSize: 44,
                      fontWeight: FontWeight.bold,
                      fontFamily: 'monospace',
                    ),
                  ),
                ),
                const SizedBox(height: 16),
                if (pending)
                  FilledButton.icon(
                    onPressed: _busy
                        ? null
                        : () =>
                              _execute(() => _service.startRace(widget.raceId)),
                    icon: const Icon(Icons.play_arrow),
                    label: const Text('INICIAR CARRERA'),
                  ),
                if (active)
                  OutlinedButton.icon(
                    onPressed: _busy ? null : _confirmFinish,
                    icon: const Icon(Icons.stop),
                    label: const Text('FINALIZAR CARRERA'),
                  ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              Expanded(child: _stat('Corredores', _runners.length)),
              Expanded(child: _stat('En meta', finished)),
              Expanded(child: _stat('Registros', _results.length)),
            ],
          ),
          const SizedBox(height: 20),
          if (status != 'finished')
            OutlinedButton.icon(
              onPressed: _busy ? null : _registerRunner,
              icon: const Icon(Icons.person_add),
              label: const Text('Registrar corredor'),
            ),
          if (active) ...[
            const SizedBox(height: 20),
            const Text(
              'Control de paso',
              style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 12),
            DropdownButton<String>(
              value: _checkpointId,
              isExpanded: true,
              items: _checkpoints.map((checkpoint) {
                return DropdownMenuItem<String>(
                  value: checkpoint['id'] as String,
                  child: Text(checkpoint['name'] as String),
                );
              }).toList(),
              onChanged: _busy
                  ? null
                  : (value) {
                      setState(() => _checkpointId = value);
                    },
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _bibController,
              enabled: !_busy,
              keyboardType: TextInputType.text,
              decoration: const InputDecoration(
                labelText: 'Numero de dorsal',
                prefixIcon: Icon(Icons.numbers),
              ),
              onSubmitted: (_) => _recordPass(),
            ),
            const SizedBox(height: 12),
            FilledButton.icon(
              onPressed: _busy ? null : _recordPass,
              icon: const Icon(Icons.flag),
              label: const Text('REGISTRAR PASO'),
            ),
          ],
          const SizedBox(height: 24),
          const Text(
            'Tiempos registrados',
            style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 12),
          if (_results.isEmpty) const Text('Sin registros todavia'),
          for (final result in _results)
            Card(
              child: ListTile(
                leading: CircleAvatar(child: Text('${result['bib']}')),
                title: Text('${result['name']}'),
                subtitle: Text('${result['checkpoint']}'),
                trailing: Text(
                  TimeFormatter.format(result['elapsed_ms'] as int),
                ),
              ),
            ),
        ],
      ),
    );
  }

  Widget _stat(String label, int value) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 16),
        child: Column(
          children: [
            Text(
              '$value',
              style: const TextStyle(
                fontSize: 26,
                color: AppTheme.primary,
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
