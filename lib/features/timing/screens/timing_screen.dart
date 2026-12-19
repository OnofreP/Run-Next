import 'package:material_ui/material_ui.dart';

import '../services/race_service.dart';
import 'race_detail_screen.dart';

class TimingScreen extends StatefulWidget {
  const TimingScreen({super.key});

  @override
  State<TimingScreen> createState() => _TimingScreenState();
}

class _TimingScreenState extends State<TimingScreen> {
  final _service = RaceService();

  late Future<List<Map<String, Object?>>> _races;

  @override
  void initState() {
    super.initState();
    _races = _service.getRaces();
  }

  void _reload() {
    setState(() {
      _races = _service.getRaces();
    });
  }

  // Mostramos los datos necesarios para crear la carrera.
  Future<void> _createRace() async {
    final name = TextEditingController();
    final distance = TextEditingController();

    final result = await showDialog<(String, double)>(
      context: context,
      builder: (dialogContext) {
        return AlertDialog(
          title: const Text('Nueva carrera'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: name,
                decoration: const InputDecoration(
                  labelText: 'Nombre de la carrera',
                ),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: distance,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                decoration: const InputDecoration(
                  labelText: 'Distancia en kilometros',
                ),
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialogContext),
              child: const Text('Cancelar'),
            ),
            FilledButton(
              onPressed: () {
                final km = double.tryParse(distance.text.replaceAll(',', '.'));

                if (name.text.trim().isEmpty ||
                    km == null ||
                    !km.isFinite ||
                    km <= 0) {
                  return;
                }

                Navigator.pop(dialogContext, (name.text.trim(), km * 1000));
              },
              child: const Text('Crear carrera'),
            ),
          ],
        );
      },
    );

    name.dispose();
    distance.dispose();

    if (result == null || !mounted) return;

    try {
      await _service.createRace(name: result.$1, distanceM: result.$2);

      if (mounted) _reload();
    } catch (error) {
      if (!mounted) return;

      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(error.toString())));
    }
  }

  String _status(String value) {
    return switch (value) {
      'active' => 'En curso',
      'finished' => 'Finalizada',
      _ => 'Pendiente',
    };
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _createRace,
        icon: const Icon(Icons.add),
        label: const Text('Nueva carrera'),
      ),
      body: FutureBuilder<List<Map<String, Object?>>>(
        future: _races,
        builder: (context, snapshot) {
          if (snapshot.hasError) {
            return Center(child: Text('Error: ${snapshot.error}'));
          }

          if (!snapshot.hasData) {
            return const Center(child: CircularProgressIndicator());
          }

          final races = snapshot.data!;

          if (races.isEmpty) {
            return const Center(
              child: Text('Todavia no hay carreras registradas'),
            );
          }

          return ListView(
            padding: const EdgeInsets.fromLTRB(16, 16, 16, 100),
            children: [
              const Text(
                'Mis carreras',
                style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 16),
              for (final race in races)
                Card(
                  child: ListTile(
                    leading: const Icon(Icons.directions_run),
                    title: Text(race['name'] as String),
                    subtitle: Text(
                      '${(race['distance_m'] as num) / 1000} km'
                      ' · ${_status(race['status'] as String)}',
                    ),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () async {
                      await Navigator.of(context).push(
                        MaterialPageRoute<void>(
                          builder: (_) =>
                              RaceDetailScreen(raceId: race['id'] as String),
                        ),
                      );

                      if (mounted) _reload();
                    },
                  ),
                ),
            ],
          );
        },
      ),
    );
  }
}
