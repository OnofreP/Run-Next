import 'package:flutter_test/flutter_test.dart';
import 'package:run_next/features/routes/services/running_stats.dart';

void main() {
  test('Ritmo de cinco minutos por kilometro', () {
    expect(RunningStats.pace(1000, 300000), '5:00');
  });

  test('Ritmo de seis minutos y treinta segundos', () {
    expect(RunningStats.pace(5000, 1950000), '6:30');
  });

  test('Ritmo sin distancia suficiente', () {
    expect(RunningStats.pace(0, 1000), '--:--');
  });

  test('Velocidad promedio de doce kilometros por hora', () {
    expect(RunningStats.averageSpeed(1000, 300000), 12);
  });

  test('Velocidad maxima registrada', () {
    expect(
      RunningStats.maxSpeed([
        {'speed': 2.0},
        {'speed': 4.0},
        {'speed': 3.0},
      ]),
      closeTo(14.4, 0.001),
    );
  });

  test('Velocidad sin tiempo registrado', () {
    expect(RunningStats.averageSpeed(1000, 0), 0);
  });
}
