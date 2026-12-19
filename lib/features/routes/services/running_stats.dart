class RunningStats {
  // Calculamos el ritmo promedio en minutos por kilometro.
  static String pace(double meters, int milliseconds) {
    if (meters < 10 || milliseconds <= 0) return '--:--';

    final seconds = (milliseconds / 1000 / (meters / 1000)).round();

    final minutes = seconds ~/ 60;
    final remaining = seconds % 60;

    return '$minutes:${remaining.toString().padLeft(2, '0')}';
  }

  // Velocidad promedio en kilometros por hora.
  static double averageSpeed(double meters, int milliseconds) {
    if (milliseconds <= 0) return 0;

    return (meters / 1000) / (milliseconds / 3600000);
  }

  // Velocidad maxima de los puntos GPS almacenados.
  static double maxSpeed(List<Map<String, Object?>> points) {
    double maximum = 0;

    for (final point in points) {
      final speed = (point['speed'] as num?)?.toDouble() ?? 0;

      if (speed.isFinite && speed > maximum) {
        maximum = speed;
      }
    }

    return maximum * 3.6;
  }
}
