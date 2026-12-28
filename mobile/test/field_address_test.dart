import 'package:flutter_test/flutter_test.dart';
import 'package:run_next/features/field/field_sync.dart';

void main() {
  test('El nucleo solo admite HTTPS a IP privada en el puerto 8021', () {
    expect(
      FieldSync.validateAddress('https://192.168.1.8:8021').host,
      '192.168.1.8',
    );
    expect(FieldSync.validateAddress('https://10.0.0.1:8021').host, '10.0.0.1');
    for (final invalid in [
      'http://192.168.1.8:8021',
      'https://8.8.8.8:8021',
      'https://192.168.1.8:8020',
      'https://192.168.1.8:8021/otra',
      'https://192.168.1.8:8021?token=123',
      'https://usuario@192.168.1.8:8021',
    ]) {
      expect(() => FieldSync.validateAddress(invalid), throwsFormatException);
    }
  });

  test('Valida huella SHA-256 sin aceptar huella vacia', () {
    final pin = List.filled(32, 'AB').join(':');
    expect(FieldSync.normalizePin(pin), List.filled(32, 'ab').join());
    expect(() => FieldSync.normalizePin(''), throwsFormatException);
    expect(() => FieldSync.normalizePin('xx'), throwsFormatException);
  });
}
