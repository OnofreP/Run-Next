import 'package:sqflite/sqflite.dart';
import 'package:uuid/uuid.dart';

import '../../../core/database/app_database.dart';

class CategoryService {
  final _uuid = const Uuid();

  // Convertimos el dorsal a un numero valido.
  static int parseBib(String bib) {
    final value = bib.trim();

    if (!RegExp(r'^[0-9]+$').hasMatch(value)) {
      throw ArgumentError('Dorsal invalido');
    }

    final number = int.tryParse(value);

    if (number == null || number <= 0 || number > 999999999) {
      throw ArgumentError('Dorsal fuera de rango');
    }

    return number;
  }

  // Verificamos si dos rangos tienen dorsales en comun.
  static bool overlaps(int startA, int endA, int startB, int endB) {
    return startA <= endB && startB <= endA;
  }

  Future<String> createCategory({
    required String raceId,
    required String name,
    required int bibFrom,
    required int bibTo,
  }) async {
    if (name.trim().isEmpty ||
        bibFrom <= 0 ||
        bibTo < bibFrom ||
        bibTo > 999999999) {
      throw ArgumentError('Categoria o rango invalido');
    }

    final db = await AppDatabase.instance.database;

    return db.transaction((txn) async {
      final races = await txn.query(
        'races',
        where: 'id = ? AND status = ?',
        whereArgs: [raceId, 'pending'],
      );

      if (races.isEmpty) {
        throw StateError('Solo podemos configurar carreras pendientes');
      }

      final conflicts = await txn.rawQuery(
        '''
        SELECT c.name
        FROM race_category_ranges r
        JOIN race_categories c ON c.id = r.category_id
        WHERE c.race_id = ?
          AND r.bib_from <= ?
          AND r.bib_to >= ?
      ''',
        [raceId, bibTo, bibFrom],
      );

      if (conflicts.isNotEmpty) {
        throw StateError('El rango coincide con ${conflicts.first['name']}');
      }

      final existing = await txn.query(
        'race_categories',
        where: 'race_id = ? AND name = ?',
        whereArgs: [raceId, name.trim()],
      );

      final String categoryId;

      if (existing.isEmpty) {
        categoryId = _uuid.v4();

        await txn.insert('race_categories', {
          'id': categoryId,
          'race_id': raceId,
          'name': name.trim(),
        });
      } else {
        categoryId = existing.first['id'] as String;
      }

      await txn.insert('race_category_ranges', {
        'id': _uuid.v4(),
        'category_id': categoryId,
        'bib_from': bibFrom,
        'bib_to': bibTo,
      });

      return categoryId;
    });
  }

  Future<List<Map<String, Object?>>> getCategories(String raceId) async {
    final db = await AppDatabase.instance.database;

    return db.rawQuery(
      '''
      SELECT
        c.id,
        c.name,
        r.id AS range_id,
        r.bib_from,
        r.bib_to
      FROM race_categories c
      JOIN race_category_ranges r ON r.category_id = c.id
      WHERE c.race_id = ?
      ORDER BY r.bib_from
    ''',
      [raceId],
    );
  }

  // Identificamos la categoria usando solamente el dorsal.
  static Future<String?> resolveCategory(
    DatabaseExecutor db,
    String raceId,
    int bib,
  ) async {
    final rows = await db.rawQuery(
      '''
      SELECT c.name
      FROM race_categories c
      JOIN race_category_ranges r ON r.category_id = c.id
      WHERE c.race_id = ?
        AND ? BETWEEN r.bib_from AND r.bib_to
    ''',
      [raceId, bib],
    );

    if (rows.length > 1) {
      throw StateError('Existen rangos superpuestos');
    }

    return rows.isEmpty ? null : rows.first['name'] as String;
  }
}
