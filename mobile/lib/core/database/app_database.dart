import 'package:path/path.dart';
import 'package:sqflite/sqflite.dart';

class AppDatabase {
  AppDatabase._();

  static final AppDatabase instance = AppDatabase._();

  Future<Database>? _database;

  // Abrimos la base una sola vez para toda la app.
  Future<Database> get database => _database ??= _initialize();

  Future<Database> _initialize() async {
    final directory = await getDatabasesPath();

    return openDatabase(
      join(directory, 'run_next.db'),
      version: 4,
      onConfigure: (db) async {
        await db.execute('PRAGMA foreign_keys = ON');
      },
      onCreate: _createTables,
      onUpgrade: (db, oldVersion, newVersion) async {
        if (oldVersion < 2) {
          await _createRouteCheckpoints(db);
        }
        if (oldVersion < 3) {
          await _createGpsDiagnostics(db);
        }
        if (oldVersion < 4) {
          await _upgradeRaceConfiguration(db);
        }
      },
    );
  }

  Future<void> _createTables(Database db, int version) async {
    final batch = db.batch();

    // Informacion general de las carreras.
    batch.execute('''
      CREATE TABLE races (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        distance_m REAL NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'pending'
          CHECK(status IN ('pending', 'active', 'finished')),
        created_at INTEGER NOT NULL,
        started_at INTEGER,
        finished_at INTEGER
      )
    ''');

    // Corredores registrados dentro de cada carrera.
    batch.execute('''
      CREATE TABLE runners (
        id TEXT PRIMARY KEY,
        race_id TEXT NOT NULL,
        bib TEXT NOT NULL,
        name TEXT NOT NULL,
        category TEXT,
        UNIQUE(race_id, bib),
        FOREIGN KEY(race_id)
          REFERENCES races(id) ON DELETE CASCADE
      )
    ''');

    // Puntos de control dentro del recorrido.
    batch.execute('''
      CREATE TABLE checkpoints (
        id TEXT PRIMARY KEY,
        race_id TEXT NOT NULL,
        name TEXT NOT NULL,
        position INTEGER NOT NULL,
        type TEXT NOT NULL
          CHECK(type IN ('start', 'intermediate', 'finish')),
        UNIQUE(race_id, position),
        FOREIGN KEY(race_id)
          REFERENCES races(id) ON DELETE CASCADE
      )
    ''');

    // Registro de paso de cada corredor.
    batch.execute('''
      CREATE TABLE timing_records (
        id TEXT PRIMARY KEY,
        runner_id TEXT NOT NULL,
        checkpoint_id TEXT NOT NULL,
        recorded_at INTEGER NOT NULL,
        elapsed_ms INTEGER NOT NULL
          CHECK(elapsed_ms >= 0),
        synced INTEGER NOT NULL DEFAULT 0,
        UNIQUE(runner_id, checkpoint_id),
        FOREIGN KEY(runner_id)
          REFERENCES runners(id) ON DELETE CASCADE,
        FOREIGN KEY(checkpoint_id)
          REFERENCES checkpoints(id) ON DELETE CASCADE
      )
    ''');

    // Recorridos registrados mediante GPS.
    batch.execute('''
      CREATE TABLE routes (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        distance_m REAL NOT NULL DEFAULT 0,
        duration_ms INTEGER NOT NULL DEFAULT 0,
        started_at INTEGER NOT NULL,
        finished_at INTEGER,
        status TEXT NOT NULL DEFAULT 'recording'
          CHECK(status IN ('recording', 'finished'))
      )
    ''');

    // Coordenadas obtenidas durante el recorrido.
    batch.execute('''
      CREATE TABLE route_points (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        route_id TEXT NOT NULL,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        altitude REAL,
        accuracy REAL,
        speed REAL,
        recorded_at INTEGER NOT NULL,
        FOREIGN KEY(route_id)
          REFERENCES routes(id) ON DELETE CASCADE
      )
    ''');

    batch.execute('''
      CREATE INDEX idx_timing_checkpoint
      ON timing_records(checkpoint_id, recorded_at)
    ''');

    batch.execute('''
      CREATE INDEX idx_route_points
      ON route_points(route_id, recorded_at)
    ''');

    await batch.commit(noResult: true);
    await _createRouteCheckpoints(db);
    await _createGpsDiagnostics(db);
    await _upgradeRaceConfiguration(db);
  }

  Future<void> _createRouteCheckpoints(Database db) async {
    await db.execute('''
      CREATE TABLE IF NOT EXISTS route_checkpoints (
        id TEXT PRIMARY KEY,
        route_id TEXT NOT NULL,
        name TEXT NOT NULL,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        altitude REAL,
        accuracy REAL,
        distance_m REAL NOT NULL,
        recorded_at INTEGER NOT NULL,
        FOREIGN KEY(route_id)
          REFERENCES routes(id) ON DELETE CASCADE
      )
    ''');
  }

  Future<void> _createGpsDiagnostics(Database db) async {
    await db.execute('''
      CREATE TABLE IF NOT EXISTS gps_diagnostics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        route_id TEXT NOT NULL,
        latitude REAL,
        longitude REAL,
        altitude REAL,
        accuracy REAL,
        speed REAL,
        recorded_at INTEGER NOT NULL,
        received_at INTEGER NOT NULL,
        accepted INTEGER NOT NULL DEFAULT 0,
        reason TEXT NOT NULL,
        FOREIGN KEY(route_id)
          REFERENCES routes(id) ON DELETE CASCADE
      )
    ''');

    await db.execute('''
      CREATE INDEX IF NOT EXISTS idx_gps_diagnostics_route
      ON gps_diagnostics(route_id, recorded_at)
    ''');
  }

  Future<void> _upgradeRaceConfiguration(Database db) async {
    await db.execute('ALTER TABLE races ADD COLUMN scheduled_at INTEGER');

    await db.execute(
      'ALTER TABLE races ADD COLUMN route_id TEXT REFERENCES routes(id) ON DELETE SET NULL',
    );

    await db.execute('ALTER TABLE checkpoints ADD COLUMN latitude REAL');

    await db.execute('ALTER TABLE checkpoints ADD COLUMN longitude REAL');

    await db.execute('ALTER TABLE checkpoints ADD COLUMN distance_m REAL');

    await db.execute('''
      CREATE TABLE race_categories (
        id TEXT PRIMARY KEY,
        race_id TEXT NOT NULL,
        name TEXT NOT NULL COLLATE NOCASE,
        UNIQUE(race_id, name),
        FOREIGN KEY(race_id)
          REFERENCES races(id) ON DELETE CASCADE
      )
    ''');

    await db.execute('''
      CREATE TABLE race_category_ranges (
        id TEXT PRIMARY KEY,
        category_id TEXT NOT NULL,
        bib_from INTEGER NOT NULL CHECK(bib_from > 0),
        bib_to INTEGER NOT NULL CHECK(bib_to >= bib_from),
        FOREIGN KEY(category_id)
          REFERENCES race_categories(id) ON DELETE CASCADE
      )
    ''');

    await db.execute('''
      CREATE INDEX idx_race_category_ranges
      ON race_category_ranges(category_id, bib_from, bib_to)
    ''');
  }
}
