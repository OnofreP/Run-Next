import 'package:geolocator/geolocator.dart';
import 'package:uuid/uuid.dart';

import '../../../core/database/app_database.dart';

class RouteMetricsService {
  final _uuid = const Uuid();

  // Guardamos la ubicacion exacta del punto de control.
  Future<void> addCheckpoint({
    required String routeId,
    required Position position,
    required double distance,
  }) async {
    if (!position.accuracy.isFinite ||
        position.accuracy <= 0 ||
        position.accuracy > 25) {
      throw StateError('Espera una mejor precision GPS');
    }

    final age = DateTime.now().difference(position.timestamp);

    if (age.abs() > const Duration(seconds: 15)) {
      throw StateError('La ubicacion GPS no esta actualizada');
    }

    final db = await AppDatabase.instance.database;

    await db.transaction((txn) async {
      final routes = await txn.query(
        'routes',
        where: 'id = ? AND status = ?',
        whereArgs: [routeId, 'recording'],
      );

      if (routes.isEmpty) {
        throw StateError('Recorrido no activo');
      }

      final checkpoints = await txn.query(
        'route_checkpoints',
        where: 'route_id = ?',
        whereArgs: [routeId],
      );

      await txn.insert('route_checkpoints', {
        'id': _uuid.v4(),
        'route_id': routeId,
        'name': 'Checkpoint ${checkpoints.length + 1}',
        'latitude': position.latitude,
        'longitude': position.longitude,
        'altitude': position.altitude,
        'accuracy': position.accuracy,
        'distance_m': distance,
        'recorded_at': position.timestamp.millisecondsSinceEpoch,
      });
    });
  }

  Future<List<Map<String, Object?>>> getCheckpoints(String routeId) async {
    final db = await AppDatabase.instance.database;

    return db.query(
      'route_checkpoints',
      where: 'route_id = ?',
      whereArgs: [routeId],
      orderBy: 'recorded_at ASC',
    );
  }

  // Calculamos el desnivel evitando pequenas variaciones.
  static (double, double) elevation(List<Map<String, Object?>> points) {
    double positive = 0;
    double negative = 0;
    double? previous;

    for (final point in points) {
      final altitude = (point['altitude'] as num?)?.toDouble();

      if (altitude == null || !altitude.isFinite) continue;

      if (previous == null) {
        previous = altitude;
        continue;
      }

      final difference = altitude - previous;

      if (difference.abs() < 3) continue;

      if (difference > 0) {
        positive += difference;
      } else {
        negative += difference.abs();
      }

      previous = altitude;
    }

    return (positive, negative);
  }
}
