import 'dart:io';
import 'dart:convert';

import 'package:geolocator/geolocator.dart';
import 'package:path_provider/path_provider.dart';

import '../../../core/database/app_database.dart';

class GpsDiagnosticsService {
  // Guardamos todas las muestras que entrega Android.
  Future<int> register(
    String routeId,
    Position position,
    int receivedAt,
  ) async {
    final db = await AppDatabase.instance.database;

    return db.insert('gps_diagnostics', {
      'route_id': routeId,
      'latitude': position.latitude,
      'longitude': position.longitude,
      'altitude': position.altitude,
      'accuracy': position.accuracy,
      'speed': position.speed,
      'recorded_at': position.timestamp.millisecondsSinceEpoch,
      'received_at': receivedAt,
      'accepted': 0,
      'reason': 'pending',
    });
  }

  Future<void> resolve(int id, bool accepted, String reason) async {
    final db = await AppDatabase.instance.database;

    await db.update(
      'gps_diagnostics',
      {'accepted': accepted ? 1 : 0, 'reason': reason},
      where: 'id = ?',
      whereArgs: [id],
    );
  }

  Future<List<Map<String, Object?>>> getSamples(String routeId) async {
    final db = await AppDatabase.instance.database;

    return db.query(
      'gps_diagnostics',
      where: 'route_id = ?',
      whereArgs: [routeId],
      orderBy: 'id ASC',
    );
  }

  Future<File> exportJson(String routeId) async {
    final samples = await getSamples(routeId);

    final directory = await getTemporaryDirectory();

    final file = File('${directory.path}/gps_diagnostics_$routeId.json');

    return file.writeAsString(
      const JsonEncoder.withIndent('  ').convert({
        'route_id': routeId,
        'total_samples': samples.length,
        'samples': samples,
      }),
    );
  }
}
