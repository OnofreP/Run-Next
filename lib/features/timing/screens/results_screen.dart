import 'package:material_ui/material_ui.dart';
import 'package:share_plus/share_plus.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/utils/time_formatter.dart';
import '../services/results_service.dart';

class ResultsScreen extends StatefulWidget {
  final String raceId;
  final String raceName;

  const ResultsScreen({
    super.key,
    required this.raceId,
    required this.raceName,
  });

  @override
  State<ResultsScreen> createState() => _ResultsScreenState();
}

class _ResultsScreenState extends State<ResultsScreen> {
  final _service = ResultsService();

  late Future<List<Map<String, Object?>>> _ranking;

  @override
  void initState() {
    super.initState();
    _ranking = _service.getRanking(widget.raceId);
  }

  Future<void> _export() async {
    try {
      final file = await _service.exportCsv(widget.raceId);

      await SharePlus.instance.share(
        ShareParams(
          files: [XFile(file.path)],
          subject: 'Resultados ${widget.raceName}',
        ),
      );
    } catch (error) {
      if (!mounted) return;

      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(error.toString())));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Clasificacion general'),
        actions: [
          IconButton(
            tooltip: 'Exportar CSV',
            onPressed: _export,
            icon: const Icon(Icons.download),
          ),
        ],
      ),
      body: FutureBuilder<List<Map<String, Object?>>>(
        future: _ranking,
        builder: (context, snapshot) {
          if (snapshot.hasError) {
            return Center(child: Text('${snapshot.error}'));
          }

          if (!snapshot.hasData) {
            return const Center(child: CircularProgressIndicator());
          }

          final ranking = snapshot.data!;

          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Text(
                widget.raceName,
                style: const TextStyle(
                  fontSize: 26,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 8),
              Text('${ranking.length} corredores en meta'),
              const SizedBox(height: 20),
              FilledButton.icon(
                onPressed: _export,
                icon: const Icon(Icons.download),
                label: const Text('EXPORTAR RESULTADOS CSV'),
              ),
              const SizedBox(height: 20),
              if (ranking.isEmpty) const Text('Todavia no hay llegadas a meta'),
              for (var i = 0; i < ranking.length; i++)
                Card(
                  child: ListTile(
                    leading: CircleAvatar(
                      backgroundColor: i < 3
                          ? AppTheme.primary
                          : AppTheme.surface,
                      foregroundColor: i < 3 ? Colors.black : Colors.white,
                      child: Text('${i + 1}'),
                    ),
                    title: Text('${ranking[i]['name']}'),
                    subtitle: Text(
                      'Dorsal ${ranking[i]['bib']}'
                      ' · ${ranking[i]['category'] ?? ''}',
                    ),
                    trailing: Text(
                      TimeFormatter.format(ranking[i]['elapsed_ms'] as int),
                    ),
                  ),
                ),
            ],
          );
        },
      ),
    );
  }
}
