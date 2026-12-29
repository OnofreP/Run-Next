/// Reglas puras para la cola de capturas; sin conexión ni plugins.
class StationCapture {
  static int parseBib(String value) {
    if (!RegExp(r'^[0-9]{1,9}$').hasMatch(value)) {
      throw const FormatException('Dorsal inválido');
    }
    final bib = int.parse(value);
    if (bib < 1 || bib > 999999999) {
      throw const FormatException('Dorsal inválido');
    }
    return bib;
  }

  static Map<String, dynamic> identify(Map<String, dynamic> original, int bib) {
    if (original['bib'] != null) {
      throw StateError('La marca ya tiene dorsal');
    }
    if (bib < 1 || bib > 999999999) {
      throw const FormatException('Dorsal inválido');
    }
    return {...original, 'bib': bib};
  }

  static String? category(Map<String, dynamic> assignment, int bib) {
    final intervals = assignment['category_ranges'] as List? ?? const [];
    for (final item in intervals) {
      final range = item as Map;
      if (bib >= (range['bib_from'] as int) &&
          bib <= (range['bib_to'] as int)) {
        return range['category_name'] as String?;
      }
    }
    return null;
  }
}
