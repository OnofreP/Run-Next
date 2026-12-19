import 'dart:io';

import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

import '../../../core/utils/time_formatter.dart';
import 'race_service.dart';

class ResultsService {
  final _raceService = RaceService();

  // Protegemos los campos de texto del archivo CSV.
  String _escape(Object? value) {
    var text = value?.toString() ?? '';

    if (RegExp(r'^[\s]*[=+\-@]').hasMatch(text)) {
      text = "'$text";
    }

    return '"${text.replaceAll('"', '""')}"';
  }

  // Clasificacion general por tiempo de llegada a meta.
  Future<List<Map<String, Object?>>> getRanking(String raceId) async {
    final results = await _raceService.getResults(raceId);

    final ranking = results
        .where((row) => row['checkpoint_type'] == 'finish')
        .toList();

    ranking.sort(
      (a, b) => (a['elapsed_ms'] as int).compareTo(b['elapsed_ms'] as int),
    );

    return ranking;
  }

  Future<File> exportCsv(String raceId) async {
    final results = await _raceService.getResults(raceId);

    final buffer = StringBuffer();

    // BOM para conservar acentos en Excel.
    buffer.write('\uFEFF');

    buffer.writeln(
      'Dorsal,Nombre,Categoria,Checkpoint,Tiempo,'
      'Milisegundos,Fecha UTC',
    );

    for (final row in results) {
      final elapsed = row['elapsed_ms'] as int;

      final values = [
        row['bib'],
        row['name'],
        row['category'],
        row['checkpoint'],
        TimeFormatter.format(elapsed),
        elapsed,
        DateTime.fromMillisecondsSinceEpoch(
          row['recorded_at'] as int,
          isUtc: true,
        ).toIso8601String(),
      ];

      buffer.writeln(values.map(_escape).join(','));
    }

    final directory = await getTemporaryDirectory();

    final file = File(p.join(directory.path, 'run_next_$raceId.csv'));

    return file.writeAsString(buffer.toString());
  }
}
