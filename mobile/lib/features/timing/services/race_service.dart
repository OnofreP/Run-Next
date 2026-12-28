import 'category_service.dart';

import 'package:uuid/uuid.dart';

import '../../../core/database/app_database.dart';

class RaceService {
  final _uuid = const Uuid();

  // Creamos una carrera con sus puntos de control.
  Future<String> createRace({
    required String name,
    required double distanceM,
  }) async {
    if (name.trim().isEmpty || !distanceM.isFinite || distanceM <= 0) {
      throw ArgumentError('Datos de carrera invalidos');
    }

    final db = await AppDatabase.instance.database;
    final raceId = _uuid.v4();

    await db.transaction((txn) async {
      await txn.insert('races', {
        'id': raceId,
        'name': name.trim(),
        'distance_m': distanceM,
        'created_at': DateTime.now().millisecondsSinceEpoch,
      });

      final checkpoints = [
        ('Salida', 'start'),
        ('Checkpoint 1', 'intermediate'),
        ('Meta', 'finish'),
      ];

      for (var i = 0; i < checkpoints.length; i++) {
        await txn.insert('checkpoints', {
          'id': _uuid.v4(),
          'race_id': raceId,
          'name': checkpoints[i].$1,
          'type': checkpoints[i].$2,
          'position': i,
        });
      }
    });

    return raceId;
  }

  // Obtenemos todas las carreras almacenadas.
  Future<List<Map<String, Object?>>> getRaces() async {
    final db = await AppDatabase.instance.database;

    return db.query('races', orderBy: 'created_at DESC');
  }

  // Registramos el dorsal del corredor.
  Future<String> registerRunner({
    required String raceId,
    required String bib,
    required String name,
    String? category,
  }) async {
    if (bib.trim().isEmpty || name.trim().isEmpty) {
      throw ArgumentError('Dorsal y nombre obligatorios');
    }

    final db = await AppDatabase.instance.database;
    final id = _uuid.v4();

    await db.insert('runners', {
      'id': id,
      'race_id': raceId,
      'bib': bib.trim(),
      'name': name.trim(),
      'category': category,
    });

    return id;
  }

  Future<List<Map<String, Object?>>> getRunners(String raceId) async {
    final db = await AppDatabase.instance.database;

    return db.query(
      'runners',
      where: 'race_id = ?',
      whereArgs: [raceId],
      orderBy: 'bib ASC',
    );
  }

  Future<List<Map<String, Object?>>> getCheckpoints(String raceId) async {
    final db = await AppDatabase.instance.database;

    return db.query(
      'checkpoints',
      where: 'race_id = ?',
      whereArgs: [raceId],
      orderBy: 'position ASC',
    );
  }

  // Guardamos la hora oficial de salida.
  Future<void> startRace(String raceId) async {
    final db = await AppDatabase.instance.database;

    final updated = await db.update(
      'races',
      {'status': 'active', 'started_at': DateTime.now().millisecondsSinceEpoch},
      where: 'id = ? AND status = ?',
      whereArgs: [raceId, 'pending'],
    );

    if (updated != 1) {
      throw StateError('La carrera no puede iniciarse');
    }
  }

  // Registramos el paso sin depender de internet.

  Future<void> recordPass({
    required String raceId,
    required String bib,
    required String checkpointId,
  }) async {
    final now = DateTime.now().millisecondsSinceEpoch;
    final number = CategoryService.parseBib(bib);
    final normalizedBib = number.toString();

    final db = await AppDatabase.instance.database;

    await db.transaction((txn) async {
      final races = await txn.query(
        'races',
        where: 'id = ? AND status = ?',
        whereArgs: [raceId, 'active'],
      );

      if (races.isEmpty) {
        throw StateError('La carrera no esta activa');
      }

      final checkpoints = await txn.query(
        'checkpoints',
        where: 'id = ? AND race_id = ?',
        whereArgs: [checkpointId, raceId],
      );

      if (checkpoints.isEmpty) {
        throw StateError('Checkpoint invalido');
      }

      final start = races.first['started_at'] as int;
      final elapsed = now - start;

      if (elapsed < 0) {
        throw StateError('Error en el reloj del dispositivo');
      }

      final category = await CategoryService.resolveCategory(
        txn,
        raceId,
        number,
      );

      final runners = await txn.query(
        'runners',
        where: 'race_id = ? AND bib = ?',
        whereArgs: [raceId, normalizedBib],
      );

      final String runnerId;

      if (runners.isEmpty) {
        runnerId = _uuid.v4();

        await txn.insert('runners', {
          'id': runnerId,
          'race_id': raceId,
          'bib': normalizedBib,
          'name': '',
          'category': category,
        });
      } else {
        runnerId = runners.first['id'] as String;

        await txn.update(
          'runners',
          {'category': category ?? runners.first['category']},
          where: 'id = ?',
          whereArgs: [runnerId],
        );
      }

      final existing = await txn.query(
        'timing_records',
        where: 'runner_id = ? AND checkpoint_id = ?',
        whereArgs: [runnerId, checkpointId],
      );

      if (existing.isNotEmpty) {
        throw StateError(
          'El dorsal $normalizedBib ya paso por este checkpoint',
        );
      }

      await txn.insert('timing_records', {
        'id': _uuid.v4(),
        'runner_id': runnerId,
        'checkpoint_id': checkpointId,
        'recorded_at': now,
        'elapsed_ms': elapsed,
      });
    });
  }

  // Finalizamos la carrera.
  Future<void> finishRace(String raceId) async {
    final db = await AppDatabase.instance.database;

    final updated = await db.update(
      'races',
      {
        'status': 'finished',
        'finished_at': DateTime.now().millisecondsSinceEpoch,
      },
      where: 'id = ? AND status = ?',
      whereArgs: [raceId, 'active'],
    );

    if (updated != 1) {
      throw StateError('La carrera no puede finalizarse');
    }
  }

  // Consultamos los tiempos registrados.
  Future<List<Map<String, Object?>>> getResults(String raceId) async {
    final db = await AppDatabase.instance.database;

    return db.rawQuery(
      '''
      SELECT
        r.bib,
        r.name,
        r.category,
        c.name AS checkpoint,
        c.type AS checkpoint_type,
        t.elapsed_ms,
        t.recorded_at
      FROM timing_records t
      JOIN runners r ON r.id = t.runner_id
      JOIN checkpoints c ON c.id = t.checkpoint_id
      WHERE r.race_id = ?
      ORDER BY c.position, t.elapsed_ms
    ''',
      [raceId],
    );
  }
}
