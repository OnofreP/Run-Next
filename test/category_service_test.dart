import 'package:flutter_test/flutter_test.dart';
import 'package:run_next/features/timing/services/category_service.dart';

void main() {
  test('Dorsal numerico valido', () {
    expect(CategoryService.parseBib('125'), 125);
  });

  test('Normalizamos ceros iniciales', () {
    expect(CategoryService.parseBib('00125'), 125);
  });

  test('Rechazamos dorsales con letras', () {
    expect(() => CategoryService.parseBib('A125'), throwsArgumentError);
  });

  test('Rechazamos dorsales negativos', () {
    expect(() => CategoryService.parseBib('-25'), throwsArgumentError);
  });

  test('Rechazamos dorsal cero', () {
    expect(() => CategoryService.parseBib('0'), throwsArgumentError);
  });

  test('Rangos independientes', () {
    expect(CategoryService.overlaps(1, 50, 51, 100), isFalse);
  });

  test('Rangos superpuestos', () {
    expect(CategoryService.overlaps(1, 50, 40, 100), isTrue);
  });

  test('Los extremos del rango son inclusivos', () {
    expect(CategoryService.overlaps(1, 50, 50, 100), isTrue);
  });

  test('Detectamos rangos contenidos', () {
    expect(CategoryService.overlaps(1, 100, 20, 30), isTrue);
  });
}
