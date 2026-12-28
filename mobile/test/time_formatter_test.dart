import 'package:flutter_test/flutter_test.dart';
import 'package:run_next/core/utils/time_formatter.dart';

void main() {
  test('Tiempo inicial', () {
    expect(TimeFormatter.format(0), '00:00:00.000');
  });

  test('Tiempo con horas y minutos', () {
    expect(TimeFormatter.format(5076125), '01:24:36.125');
  });

  test('Tiempo superior a seis horas', () {
    expect(TimeFormatter.format(21600000), '06:00:00.000');
  });

  test('Evitar tiempos negativos', () {
    expect(TimeFormatter.format(-100), '00:00:00.000');
  });
}
