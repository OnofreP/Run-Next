import 'dart:io';

import 'package:geolocator/geolocator.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:uuid/uuid.dart';
import 'package:xml/xml.dart';

import '../../../core/database/app_database.dart';

class RouteService {
  final _uuid = const Uuid();

  // Verificamos que el GPS este disponible.
  Future<void> checkPermissions() async {
    if (!await Geolocator.isLocationServiceEnabled()) {
      throw StateError('Activa la ubicacion del dispositivo');
    }

    var permission = await Geolocator.checkPermission();

    if (permission == LocationPermission.denied) {
      permission = await Geolocator.requestPermission();
    }

    if (permission == LocationPermission.denied ||
        permission == LocationPermission.deniedForever) {
      throw StateError('Permiso de ubicacion no concedido');
    }
  }

  Future<String> createRoute(String name) async {
    final db = await AppDatabase.instance.database;
    final id = _uuid.v4();

    await db.insert('routes', {
      'id': id,
      'name': name.trim(),
      'started_at': DateTime.now().millisecondsSinceEpoch,
      'status': 'recording',
    });

    return id;
  }

  // Guardamos cada coordenada directamente en SQLite.
  Future<double> savePoint(
    String routeId,
    Position position, {
    int? diagnosticId,
  }) async {
    final db = await AppDatabase.instance.database;

    return db.transaction((txn) async {
      final routes = await txn.query(
        'routes',
        where: 'id = ? AND status = ?',
        whereArgs: [routeId, 'recording'],
      );

      if (routes.isEmpty) {
        throw StateError('El recorrido no esta activo');
      }

      var distance = (routes.first['distance_m'] as num).toDouble();

      Future<void> resolve(bool accepted, String reason) async {
        if (diagnosticId == null) return;

        await txn.update(
          'gps_diagnostics',
          {'accepted': accepted ? 1 : 0, 'reason': reason},
          where: 'id = ?',
          whereArgs: [diagnosticId],
        );
      }

      // Descartamos coordenadas con poca precision.
      if (!position.accuracy.isFinite ||
          position.accuracy > 25 ||
          position.accuracy <= 0) {
        await resolve(false, 'low_accuracy');
        return distance;
      }

      final previous = await txn.query(
        'route_points',
        where: 'route_id = ?',
        whereArgs: [routeId],
        orderBy: 'id DESC',
        limit: 1,
      );

      if (previous.isNotEmpty) {
        final last = previous.first;

        if (position.timestamp.millisecondsSinceEpoch <=
            (last['recorded_at'] as int)) {
          await resolve(false, 'invalid_timestamp');
          return distance;
        }

        final meters = Geolocator.distanceBetween(
          (last['latitude'] as num).toDouble(),
          (last['longitude'] as num).toDouble(),
          position.latitude,
          position.longitude,
        );

        if (meters < 3) {
          await resolve(false, 'minimum_distance');
          return distance;
        }

        distance += meters;
      }

      await txn.insert('route_points', {
        'route_id': routeId,
        'latitude': position.latitude,
        'longitude': position.longitude,
        'altitude': position.altitude,
        'accuracy': position.accuracy,
        'speed': position.speed,
        'recorded_at': position.timestamp.millisecondsSinceEpoch,
      });

      await txn.update(
        'routes',
        {'distance_m': distance},
        where: 'id = ?',
        whereArgs: [routeId],
      );

      await resolve(true, 'accepted');

      return distance;
    });
  }

  Future<void> finishRoute(String routeId) async {
    final db = await AppDatabase.instance.database;

    await db.rawUpdate(
      '''
      UPDATE routes
      SET status = 'finished',
          finished_at = ?,
          duration_ms = MAX(0, ? - started_at)
      WHERE id = ? AND status = 'recording'
    ''',
      [
        DateTime.now().millisecondsSinceEpoch,
        DateTime.now().millisecondsSinceEpoch,
        routeId,
      ],
    );
  }

  // Recuperamos recorridos interrumpidos al cerrar la app.
  Future<void> recoverInterruptedRoutes() async {
    final db = await AppDatabase.instance.database;

    await db.rawUpdate('''
      UPDATE routes
      SET
        status = 'finished',
        finished_at = COALESCE(
          (SELECT MAX(recorded_at)
           FROM route_points
           WHERE route_id = routes.id),
          started_at
        ),
        duration_ms = MAX(
          0,
          COALESCE(
            (SELECT MAX(recorded_at)
             FROM route_points
             WHERE route_id = routes.id),
            started_at
          ) - started_at
        )
      WHERE status = 'recording'
    ''');
  }

  Future<List<Map<String, Object?>>> getRoutes() async {
    final db = await AppDatabase.instance.database;

    return db.query('routes', orderBy: 'started_at DESC');
  }

  Future<List<Map<String, Object?>>> getPoints(String routeId) async {
    final db = await AppDatabase.instance.database;

    return db.query(
      'route_points',
      where: 'route_id = ?',
      whereArgs: [routeId],
      orderBy: 'id ASC',
    );
  }

  // Generamos un archivo GPX compatible con otras aplicaciones.
  Future<File> exportGpx(String routeId) async {
    final db = await AppDatabase.instance.database;

    final routes = await db.query(
      'routes',
      where: 'id = ?',
      whereArgs: [routeId],
    );

    if (routes.isEmpty) {
      throw StateError('Recorrido no encontrado');
    }

    final points = await getPoints(routeId);

    if (points.isEmpty) {
      throw StateError('No hay coordenadas para exportar');
    }

    final checkpoints = await db.query(
      'route_checkpoints',
      where: 'route_id = ?',
      whereArgs: [routeId],
      orderBy: 'recorded_at ASC',
    );

    final builder = XmlBuilder();

    builder.processing('xml', 'version="1.0" encoding="UTF-8"');

    builder.element(
      'gpx',
      attributes: {
        'version': '1.1',
        'creator': 'Run Next',
        'xmlns': 'http://www.topografix.com/GPX/1/1',
      },

      nest: () {
        for (final checkpoint in checkpoints) {
          builder.element(
            'wpt',
            attributes: {
              'lat': '${checkpoint['latitude']}',
              'lon': '${checkpoint['longitude']}',
            },
            nest: () {
              if (checkpoint['altitude'] != null) {
                builder.element('ele', nest: checkpoint['altitude']);
              }

              builder.element(
                'time',
                nest: DateTime.fromMillisecondsSinceEpoch(
                  checkpoint['recorded_at'] as int,
                  isUtc: true,
                ).toIso8601String(),
              );

              builder.element('name', nest: checkpoint['name']);
            },
          );
        }

        builder.element(
          'trk',
          nest: () {
            builder.element('name', nest: routes.first['name']);

            builder.element(
              'trkseg',
              nest: () {
                for (final point in points) {
                  builder.element(
                    'trkpt',
                    attributes: {
                      'lat': '${point['latitude']}',
                      'lon': '${point['longitude']}',
                    },
                    nest: () {
                      if (point['altitude'] != null) {
                        builder.element('ele', nest: point['altitude']);
                      }

                      builder.element(
                        'time',
                        nest: DateTime.fromMillisecondsSinceEpoch(
                          point['recorded_at'] as int,
                          isUtc: true,
                        ).toIso8601String(),
                      );
                    },
                  );
                }
              },
            );
          },
        );
      },
    );

    final directory = await getTemporaryDirectory();

    final file = File(p.join(directory.path, 'run_next_$routeId.gpx'));

    return file.writeAsString(
      builder.buildDocument().toXmlString(pretty: true),
    );
  }
}
