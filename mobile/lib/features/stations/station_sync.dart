import 'dart:async';
import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';
import 'package:uuid/uuid.dart';

import '../../core/services/native_service.dart';
import '../field/field_sync.dart';
import 'station_capture.dart';
import 'station_transport.dart';

class StationSync with WidgetsBindingObserver {
  StationSync._();
  static final instance = StationSync._();
  static const _native = MethodChannel('com.runnext/native');
  final _uuid = const Uuid();
  late final String _clockSession = _uuid.v4();
  Future<Database>? _opening;
  Future<Map<String, String>>? _identity;
  Timer? _timer;
  bool _syncing = false;
  bool _changing = false;
  int? _offset;
  int? _uncertainty;
  DateTime? _anchorWall;
  int? _anchorMonotonic;

  Future<Database> get _db => _opening ??= _open();

  Future<Database> _open() async => openDatabase(
    p.join(await getDatabasesPath(), 'run_next_stations.db'),
    version: 1,
    onCreate: (db, _) async {
      await db.execute(
        'CREATE TABLE config (id INTEGER PRIMARY KEY, data TEXT NOT NULL)',
      );
      await db.execute('''
        CREATE TABLE captures (
          id TEXT PRIMARY KEY,
          installation_id TEXT NOT NULL,
          device_id TEXT NOT NULL,
          core_pin TEXT NOT NULL,
          checkpoint_name TEXT NOT NULL,
          payload TEXT NOT NULL,
          state TEXT NOT NULL CHECK (state IN ('draft','pending','confirmed','review')),
          error TEXT,
          receipt TEXT
        )
      ''');
      await db.execute(
        'CREATE INDEX ix_station_capture_state ON captures(state)',
      );
    },
  );

  Future<Map<String, String>> identity() => _identity ??= _loadIdentity();

  Future<Map<String, String>> _loadIdentity() async {
    final result = await _native.invokeMapMethod<String, String>(
      'getStationIdentity',
    );
    if (result == null ||
        result['installation_id'] == null ||
        result['device_secret'] == null) {
      throw StateError('Identidad no disponible; conserva tus datos');
    }
    return result;
  }

  void start() {
    if (_timer != null) {
      return;
    }
    WidgetsBinding.instance.addObserver(this);
    _timer = Timer.periodic(
      const Duration(seconds: 8),
      (_) => unawaited(sync()),
    );
    unawaited(sync());
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      unawaited(sync());
    }
  }

  Future<Map<String, dynamic>?> configuration() async {
    final db = await _db;
    final rows = await db.query('config', where: 'id = 1');
    if (rows.isEmpty) {
      return null;
    }
    return Map<String, dynamic>.from(
      jsonDecode(rows.first['data'] as String) as Map,
    );
  }

  Future<List<Map<String, Object?>>> records() async {
    return (await _db).query('captures', orderBy: 'rowid ASC');
  }

  bool get hasClockEstimate => _offset != null;

  Future<Map<String, dynamic>> _withClock(
    Future<Map<String, dynamic>> Function() action,
  ) async {
    final before = DateTime.now().toUtc();
    final monotonicBefore = await NativeService.monotonicTime();
    final result = await action();
    final monotonicAfter = await NativeService.monotonicTime();
    final after = DateTime.now().toUtc();
    final elapsed = monotonicAfter - monotonicBefore;
    final wall = after.difference(before).inMilliseconds;
    _offset = null;
    _uncertainty = null;
    if (elapsed >= 0 && (wall - elapsed).abs() <= 250) {
      final middle = before.add(Duration(milliseconds: wall ~/ 2));
      final server = DateTime.parse(result['server_time'] as String).toUtc();
      final offset = server.difference(middle).inMilliseconds;
      if (offset.abs() > 10000) {
        throw StateError(
          'Diferencia de reloj superior a 10 s. Revisa la hora del equipo y la Dell.',
        );
      }
      _offset = offset;
      _uncertainty = (elapsed / 2).ceil() + 250;
      _anchorWall = after;
      _anchorMonotonic = monotonicAfter;
    }
    return result;
  }

  Future<void> _saveConfiguration(
    Map<String, dynamic> result,
    String address,
    String pin,
    Map<String, String> local,
  ) async {
    if (result['installation_id'] != local['installation_id'] ||
        result['device_id'] is! String) {
      throw StateError('El núcleo devolvió una identidad diferente');
    }
    final db = await _db;
    final normalizedPin = FieldSync.normalizePin(pin);
    await db.transaction((txn) async {
      final conflict = await txn.query(
        'captures',
        where: "state != 'confirmed' AND (installation_id != ? OR device_id != ? OR core_pin != ?)",
        whereArgs: [
          local['installation_id'],
          result['device_id'],
          normalizedPin,
        ],
        limit: 1,
      );
      if (conflict.isNotEmpty) {
        throw StateError(
          'Hay capturas pendientes de otra identidad o núcleo. Conserva los datos.',
        );
      }
      await txn.insert('config', {
        'id': 1,
        'data': jsonEncode({
          ...result,
          'address': address.trim(),
          'pin': normalizedPin,
        }),
      }, conflictAlgorithm: ConflictAlgorithm.replace);
    });
  }

  Future<void> pair({
    required String address,
    required String pin,
    required String code,
    required String name,
    required String type,
  }) async {
    if (_changing) {
      throw StateError('Operación de vinculación en curso');
    }
    _changing = true;
    try {
      final local = await identity();
      final normalizedPin = FieldSync.normalizePin(pin);
      final old = await configuration();
      final unresolved = (await records()).where(
        (row) => row['state'] != 'confirmed',
      );
      if (unresolved.any(
        (row) =>
            row['installation_id'] != local['installation_id'] ||
            row['core_pin'] != normalizedPin ||
            old == null ||
            row['device_id'] != old['device_id'],
      )) {
        throw StateError(
          'Conserva las capturas pendientes antes de cambiar de núcleo.',
        );
      }
      final result = await _withClock(
        () => StationTransport.request(
          address: address,
          pin: pin,
          path: '/station/v1/pair',
          body: {
            'installation_id': local['installation_id'],
            'device_secret': local['device_secret'],
            'code': code.trim(),
            'name': name.trim(),
            'type': type,
            'platform': 'android',
            'app_version': '1.0.1',
          },
        ),
      );
      await _saveConfiguration(result, address, pin, local);
    } finally {
      _changing = false;
    }
    unawaited(sync());
  }

  Future<void> refresh({String? address}) async {
    if (_changing) {
      throw StateError('Operación de vinculación en curso');
    }
    final current = await configuration();
    if (current == null) {
      throw StateError('Vincula primero la estación');
    }
    _changing = true;
    try {
      final local = await identity();
      if (current['installation_id'] != local['installation_id']) {
        throw StateError(
          'La identidad original no está disponible. Conserva los datos.',
        );
      }
      final target = address?.trim() ?? current['address'] as String;
      final pin = current['pin'] as String;
      final result = await _withClock(
        () => StationTransport.request(
          address: target,
          pin: pin,
          path: '/station/v1/config',
          secret: local['device_secret'],
        ),
      );
      if (current['device_id'] != result['device_id']) {
        throw StateError('El núcleo devolvió otro dispositivo');
      }
      await _saveConfiguration(result, target, pin, local);
    } finally {
      _changing = false;
    }
    unawaited(sync());
  }

  Future<void> capture({required DateTime instant, int? bib}) async {
    if (_changing) {
      throw StateError('Espera a que termine la vinculación');
    }
    final monotonic = await NativeService.monotonicTime();
    final current = await configuration();
    final local = await identity();
    if (current == null ||
        current['installation_id'] != local['installation_id']) {
      throw StateError('Vincula la estación y descarga su asignación.');
    }
    final assignment = current['assignment'] as Map?;
    if (assignment == null ||
        !['pending', 'active'].contains(assignment['race_status']) ||
        assignment['checkpoint_active'] != true ||
        !['manual', 'hybrid'].contains(assignment['capture_mode'])) {
      throw StateError(
        'Descarga una carrera pendiente o activa y una asignación manual.',
      );
    }
    // Una nueva sesión de app offline no hereda una calibración previa.
    // Si el reloj de pared salta o pasó mucho tiempo, se registra sin desfase.
    final anchorWall = _anchorWall;
    final anchorMono = _anchorMonotonic;
    if (anchorWall != null && anchorMono != null) {
      final monotonicElapsed = monotonic - anchorMono;
      final wallElapsed = DateTime.now()
          .toUtc()
          .difference(anchorWall)
          .inMilliseconds;
      if (monotonicElapsed < 0 ||
          monotonicElapsed > const Duration(hours: 1).inMilliseconds ||
          (wallElapsed - monotonicElapsed).abs() > 500) {
        _offset = null;
        _uncertainty = null;
      }
    }
    final id = _uuid.v4();
    final payload = <String, dynamic>{
      'message_id': id,
      'race_id': assignment['race_id'],
      'checkpoint_id': assignment['checkpoint_id'],
      'assignment_id': assignment['assignment_id'],
      'bib': null,
      'captured_at': instant.toUtc().toIso8601String(),
      'monotonic_ms': monotonic,
      'clock_session_id': _clockSession,
      'clock_offset_ms': _offset,
      'clock_uncertainty_ms': _uncertainty,
    };
    final data = bib == null ? payload : StationCapture.identify(payload, bib);
    final db = await _db;
    await db.insert('captures', {
      'id': id,
      'installation_id': local['installation_id'],
      'device_id': current['device_id'],
      'core_pin': current['pin'],
      'checkpoint_name': assignment['checkpoint_name'],
      'payload': jsonEncode(data),
      'state': bib == null ? 'draft' : 'pending',
    });
    if (bib != null) {
      unawaited(sync());
    }
  }

  Future<void> identify(String id, int bib) async {
    final local = await identity();
    final db = await _db;
    await db.transaction((txn) async {
      final rows = await txn.query(
        'captures',
        where: "id = ? AND state = 'draft' AND installation_id = ?",
        whereArgs: [id, local['installation_id']],
      );
      if (rows.length != 1) {
        throw StateError('Marca no disponible');
      }
      final old = Map<String, dynamic>.from(
        jsonDecode(rows.first['payload'] as String) as Map,
      );
      final data = StationCapture.identify(old, bib);
      await txn.update(
        'captures',
        {'payload': jsonEncode(data), 'state': 'pending', 'error': null},
        where: 'id = ?',
        whereArgs: [id],
      );
    });
    unawaited(sync());
  }

  Future<void> retryAndSync() async {
    final db = await _db;
    await db.update('captures', {
      'state': 'pending',
    }, where: "state = 'review'");
    unawaited(sync());
  }

  Future<void> sync() async {
    if (_syncing || _changing) {
      return;
    }
    _syncing = true;
    try {
      final current = await configuration();
      if (current == null) {
        return;
      }
      final local = await identity();
      if (current['installation_id'] != local['installation_id']) {
        return;
      }
      final db = await _db;
      final rows = await db.query(
        'captures',
        where: "state = 'pending' AND installation_id = ? AND device_id = ? AND core_pin = ?",
        whereArgs: [
          local['installation_id'],
          current['device_id'],
          current['pin'],
        ],
        orderBy: 'rowid ASC',
        limit: 100,
      );
      for (final row in rows) {
        final id = row['id'] as String;
        try {
          final response = await StationTransport.request(
            address: current['address'] as String,
            pin: current['pin'] as String,
            path: '/station/v1/pass',
            secret: local['device_secret'],
            body: Map<String, dynamic>.from(
              jsonDecode(row['payload'] as String) as Map,
            ),
          );
          if (response['status'] != 'CORE_CONFIRMED' ||
              response['message_id'] != id ||
              response['receipt_id'] is! String) {
            throw StateError('Confirmación del núcleo no válida');
          }
          await db.update(
            'captures',
            {
              'state': 'confirmed',
              'receipt': jsonEncode(response),
              'error': null,
            },
            where: 'id = ?',
            whereArgs: [id],
          );
        } catch (error) {
          final needsReview =
              error is StationHttpFailure &&
              ([409, 422].contains(error.status) ||
                  (error.status == 403 &&
                      !error.message.contains('deshabilitada')));
          await db.update(
            'captures',
            {'error': error.toString(), if (needsReview) 'state': 'review'},
            where: 'id = ?',
            whereArgs: [id],
          );
          // Una captura con conflicto queda en revisión sin bloquear
          // las demás. Un error de red o credencial detiene el lote.
          if (!needsReview) {
            break;
          }
        }
      }
    } catch (_) {
      // La cola permanece en SQLite y se reintenta al recuperar conexión.
    } finally {
      _syncing = false;
    }
  }
}
