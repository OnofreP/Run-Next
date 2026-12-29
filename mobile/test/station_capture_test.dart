import 'package:flutter_test/flutter_test.dart';
import 'package:run_next/features/stations/station_capture.dart';

void main() {
  test('Interpreta dorsales sin alterar el número', () {
    expect(StationCapture.parseBib('001'), 1);
    expect(StationCapture.parseBib('999999999'), 999999999);
    for (final invalid in ['', '0', '000', '-1', '12a', '1000000000']) {
      expect(() => StationCapture.parseBib(invalid), throwsFormatException);
    }
  });

  test('Identificar una marca conserva UUID, hora y asignación', () {
    final original = <String, dynamic>{
      'message_id': 'original',
      'captured_at': '2026-12-28T20:00:00Z',
      'assignment_id': 'estacion',
      'monotonic_ms': 700,
      'bib': null,
    };
    final identified = StationCapture.identify(original, 32);
    expect(identified, {...original, 'bib': 32});
    expect(original['bib'], isNull);
    expect(() => StationCapture.identify(identified, 33), throwsStateError);
  });

  test('Clasifica límites inclusivos y conserva desconocidos', () {
    final assignment = <String, dynamic>{
      'category_ranges': [
        {'bib_from': 1, 'bib_to': 50, 'category_name': 'A'},
        {'bib_from': 51, 'bib_to': 100, 'category_name': 'B'},
      ],
    };
    expect(StationCapture.category(assignment, 50), 'A');
    expect(StationCapture.category(assignment, 51), 'B');
    expect(StationCapture.category(assignment, 101), isNull);
  });
}
