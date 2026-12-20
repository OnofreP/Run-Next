import 'package:flutter_test/flutter_test.dart';
import 'package:run_next/features/routes/services/gps_signal_monitor.dart';

void main() {
  final start = DateTime.utc(2026, 12, 20, 7);

  test('GPS esperando primera muestra', () {
    final monitor = GpsSignalMonitor();

    expect(monitor.status(start), GpsSignal.waiting);
  });

  test('GPS estable', () {
    final monitor = GpsSignalMonitor();

    monitor.register(start);

    expect(
      monitor.status(start.add(const Duration(seconds: 2))),
      GpsSignal.stable,
    );
  });

  test('GPS con retraso', () {
    final monitor = GpsSignalMonitor();

    monitor.register(start);

    expect(
      monitor.status(start.add(const Duration(seconds: 10))),
      GpsSignal.delayed,
    );
  });

  test('GPS interrumpido', () {
    final monitor = GpsSignalMonitor();

    monitor.register(start);

    expect(
      monitor.status(start.add(const Duration(seconds: 30))),
      GpsSignal.interrupted,
    );
  });

  test('Registramos interrupciones largas', () {
    final monitor = GpsSignalMonitor();

    monitor.register(start);

    monitor.register(start.add(const Duration(seconds: 211)));

    expect(monitor.interruptions, 1);
    expect(monitor.maximumGapMs, 211000);
  });

  test('Reinicio del supervisor GPS', () {
    final monitor = GpsSignalMonitor();

    monitor.register(start);
    monitor.reset();

    expect(monitor.interruptions, 0);
    expect(monitor.maximumGapMs, 0);
    expect(monitor.status(start), GpsSignal.waiting);
  });
}
