import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';
import 'package:flutter/widgets.dart';
import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';
import 'package:uuid/uuid.dart';

import '../../core/database/app_database.dart';

/// Cola persistente de la operacion offline con el nucleo.
class FieldSync with WidgetsBindingObserver {
  FieldSync._();
  static final instance = FieldSync._();
  final _uuid = const Uuid();
  Future<Database>? _opening;
  Timer? _timer;
  bool _syncing = false;

  Future<Database> get _db => _opening ??= _open();

  Future<Database> _open() async => openDatabase(
    p.join(await getDatabasesPath(), 'run_next_field.db'),
    version: 1,
    onCreate: (db, version) async {
      await db.execute(
        'CREATE TABLE config (id INTEGER PRIMARY KEY, value TEXT NOT NULL)',
      );
      await db.execute('''
        CREATE TABLE outbox (
          id TEXT PRIMARY KEY,
          kind TEXT NOT NULL,
          payload TEXT NOT NULL,
          label TEXT NOT NULL,
          state TEXT NOT NULL DEFAULT 'pending',
          error TEXT,
          receipt TEXT
        )
      ''');
    },
  );

  void start() {
    if (_timer != null) return;
    WidgetsBinding.instance.addObserver(this);
    _timer = Timer.periodic(const Duration(seconds: 8), (_) {
      unawaited(sync());
    });
    unawaited(sync());
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) unawaited(sync());
  }

  Future<Map<String, dynamic>?> configuration() async {
    final db = await _db;
    final rows = await db.query('config', where: 'id = 1');
    if (rows.isEmpty) return null;
    return Map<String, dynamic>.from(
      jsonDecode(rows.first['value'] as String) as Map,
    );
  }

  Future<List<Map<String, Object?>>> records() async {
    final db = await _db;
    return db.query('outbox', orderBy: 'rowid ASC');
  }

  // Conexion local HTTPS; no se habilita trafico HTTP en Android.
  static Uri validateAddress(String address) {
    final uri = Uri.tryParse(address.trim());
    if (uri == null ||
        uri.scheme != 'https' ||
        uri.port != 8021 ||
        uri.userInfo.isNotEmpty ||
        (uri.path.isNotEmpty && uri.path != '/') ||
        uri.hasQuery ||
        uri.hasFragment) {
      throw const FormatException('Usa https://IP-DE-LA-DELL:8021');
    }
    final octets = uri.host.split('.').map(int.tryParse).toList();
    if (octets.length != 4 ||
        octets.any((i) => i == null || i < 0 || i > 255)) {
      throw const FormatException('Se requiere una direccion IPv4 privada');
    }
    final a = octets[0]!;
    final b = octets[1]!;
    if (!(a == 10 ||
        (a == 172 && b >= 16 && b <= 31) ||
        (a == 192 && b == 168))) {
      throw const FormatException('Solo se admite una red privada');
    }
    return uri;
  }

  static String normalizePin(String value) {
    final pin = value
        .replaceAll(':', '')
        .replaceAll(' ', '')
        .trim()
        .toLowerCase();
    if (!RegExp(r'^[0-9a-f]{64}$').hasMatch(pin)) {
      throw const FormatException('Huella SHA-256 incorrecta (64 caracteres)');
    }
    return pin;
  }

  Future<Map<String, dynamic>> _request(
    String address,
    String token,
    String pin,
    String path, {
    String? payload,
  }) async {
    final uri = validateAddress(address).replace(path: path);
    final expected = normalizePin(pin);
    // El certificado local no se acepta por defecto. Solo se acepta la
    // huella exacta entregada por la Dell, y dentro de su vigencia.
    final client = HttpClient(
      context: SecurityContext(withTrustedRoots: false),
    );

    client.connectionTimeout = const Duration(seconds: 3);
    client.findProxy = (_) => 'DIRECT';

    client.badCertificateCallback = (cert, host, port) {
      final now = DateTime.now();

      return host == uri.host &&
          port == uri.port &&
          !now.isBefore(cert.startValidity) &&
          !now.isAfter(cert.endValidity) &&
          sha256.convert(cert.der).toString() == expected;
    };

    try {
      final response = await (() async {
        final request = await client.openUrl(
          payload == null ? 'GET' : 'POST',
          uri,
        );
        request.followRedirects = false;
        request.headers.set(HttpHeaders.authorizationHeader, 'Bearer $token');
        if (payload != null) {
          request.headers.contentType = ContentType.json;
          request.write(payload);
        }
        final result = await request.close();
        final raw = await result.transform(utf8.decoder).join();
        final data = Map<String, dynamic>.from(jsonDecode(raw) as Map);
        if (result.statusCode != 200) {
          throw StateError('HTTP ${result.statusCode}: ${data['detail']}');
        }
        return data;
      })().timeout(const Duration(seconds: 15));
      return response;
    } finally {
      client.close(force: true);
    }
  }

  Future<void> pair(String address, String token, String pin) async {
    final before = DateTime.now().toUtc();
    final data = await _request(address, token.trim(), pin, '/field/pair');
    final after = DateTime.now().toUtc();
    final server = DateTime.parse(data['server_time'] as String);
    final midpoint = before.add(
      Duration(milliseconds: after.difference(before).inMilliseconds ~/ 2),
    );
    if (server.difference(midpoint).abs() > const Duration(seconds: 10)) {
      throw StateError(
        'Activa fecha y hora automaticas en Android y vuelve a vincular',
      );
    }
    final db = await _db;
    await db.transaction((txn) async {
      final existing = await txn.query('config', where: 'id = 1');
      if (existing.isNotEmpty) {
        final old = jsonDecode(existing.first['value'] as String) as Map;
        if (old['race_id'] != data['race_id'] ||
            old['device_id'] != data['device_id']) {
          throw StateError(
            'Esta instalacion pertenece a otra prueba. Conserva sus datos.',
          );
        }
      }
      await txn.insert('config', {
        'id': 1,
        'value': jsonEncode({
          ...data,
          'address': address.trim(),
          'token': token.trim(),
          'pin': normalizePin(pin),
        }),
      }, conflictAlgorithm: ConflictAlgorithm.replace);
    });
    unawaited(sync());
  }

  Future<void> refresh() async {
    final config = await configuration();
    if (config == null) throw StateError('Vincula primero el dispositivo');
    await pair(
      config['address'] as String,
      config['token'] as String,
      config['pin'] as String,
    );
  }

  Future<void> markPass(String checkpointId) async {
    final db = await _db;
    await db.transaction((txn) async {
      final configuration = await txn.query('config', where: 'id = 1');
      if (configuration.isEmpty) {
        throw StateError('Vincula primero el dispositivo');
      }
      final config = jsonDecode(configuration.first['value'] as String) as Map;
      if (config['route_id'] == null || config['race_status'] != 'active') {
        throw StateError(
          'Descarga la ruta y la carrera iniciada desde la Dell',
        );
      }
      final points = config['checkpoints'] as List;
      final point = points.cast<Map>().firstWhere(
        (p) => p['id'] == checkpointId,
        orElse: () => throw StateError('Checkpoint no asignado'),
      );
      final captured = DateTime.now().toUtc();
      final started = DateTime.parse(config['started_at'] as String);
      if (captured.isBefore(started)) {
        throw StateError('La carrera aun no inicia');
      }
      final saved = await txn.query('outbox', where: "kind = 'pass'");
      if (saved.any(
        (row) =>
            (jsonDecode(row['payload'] as String) as Map)['checkpoint_id'] ==
            checkpointId,
      )) {
        throw StateError('Ya registraste este checkpoint en este dispositivo');
      }
      final id = _uuid.v4();
      await txn.insert('outbox', {
        'id': id,
        'kind': 'pass',
        'label': point['name'],
        'payload': jsonEncode({
          'message_id': id,
          'checkpoint_id': checkpointId,
          'captured_at': captured.toIso8601String(),
        }),
      });
    });
    unawaited(sync());
  }

  static String _time(Object? value) => DateTime.fromMillisecondsSinceEpoch(
    value as int,
    isUtc: true,
  ).toIso8601String();

  static Map<String, Object?> _point(Map<String, Object?> row) {
    final accuracy = row['accuracy'] as num?;
    final speed = row['speed'] as num?;
    final altitude = row['altitude'] as num?;
    return {
      'latitude': row['latitude'],
      'longitude': row['longitude'],
      'altitude_m': altitude != null && altitude.isFinite ? altitude : null,
      'accuracy_m': accuracy != null && accuracy.isFinite && accuracy > 0
          ? accuracy
          : null,
      'speed_mps': speed != null && speed.isFinite && speed >= 0 ? speed : null,
      'recorded_at': _time(row['recorded_at']),
    };
  }

  /// Genera una copia inmutable del recorrido terminado, no borra su SQLite original.
  Future<bool> queueRoute(String id) async {
    final config = await configuration();
    if (config == null ||
        config['race_status'] != 'pending' ||
        config['route_id'] != null) {
      return false;
    }
    final queue = await _db;
    if ((await queue.query('outbox', where: "kind = 'route'")).isNotEmpty) {
      return false;
    }
    final db = await AppDatabase.instance.database;
    final rows = await db.query(
      'routes',
      where: "id = ? AND status = 'finished'",
      whereArgs: [id],
    );
    if (rows.isEmpty) throw StateError('Finaliza primero el recorrido');
    final route = rows.first;
    if (DateTime.parse(_time(route['started_at'])).isBefore(
      DateTime.parse(config['created_at'] as String)
          .subtract(const Duration(seconds: 30)),
    )) {
      throw StateError('El recorrido es anterior a esta prueba');
    }
    final points = await db.query(
      'route_points',
      where: 'route_id = ?',
      whereArgs: [id],
      orderBy: 'id ASC',
    );
    final markers = await db.query(
      'route_checkpoints',
      where: 'route_id = ?',
      whereArgs: [id],
      orderBy: 'recorded_at ASC',
    );
    if (markers.length < 3 || markers.length > 5) {
      throw StateError(
        'GPS: guarda entre 3 y 5 marcas, incluyendo salida y meta',
      );
    }
    if (points.length < 2 || (route['distance_m'] as num) <= 0) {
      throw StateError('GPS: recorrido sin suficientes coordenadas');
    }
    final payload = jsonEncode({
      'message_id': id,
      'name': route['name'],
      'distance_m': route['distance_m'],
      'duration_ms': route['duration_ms'],
      'started_at': _time(route['started_at']),
      'finished_at': _time(route['finished_at']),
      'points': points.map(_point).toList(),
      'markers': markers
          .map(
            (marker) => {..._point(marker), 'distance_m': marker['distance_m']},
          )
          .toList(),
    });
    final inserted = await queue.transaction((txn) async {
      if ((await txn.query('outbox', where: "kind = 'route'")).isNotEmpty) {
        return false;
      }
      await txn.insert('outbox', {
        'id': id,
        'kind': 'route',
        'label': route['name'],
        'payload': payload,
      });
      return true;
    });
    if (inserted) unawaited(sync());
    return inserted;
  }

  Future<void> sync() async {
    if (_syncing) return;
    _syncing = true;
    try {
      final config = await configuration();
      if (config == null) return;
      final db = await _db;
      final pending = await db.query(
        'outbox',
        where: "state = 'pending'",
        orderBy: 'rowid ASC',
      );
      for (final row in pending) {
        final id = row['id'] as String;
        try {
          final result = await _request(
            config['address'] as String,
            config['token'] as String,
            config['pin'] as String,
            row['kind'] == 'route' ? '/field/route' : '/field/pass',
            payload: row['payload'] as String,
          );
          if (result['status'] != 'CORE_CONFIRMED' ||
              result['message_id'] != id ||
              result['receipt_id'] is! String) {
            throw StateError('Confirmacion no valida');
          }
          await db.update(
            'outbox',
            {
              'state': 'confirmed',
              'receipt': jsonEncode(result),
              'error': null,
            },
            where: 'id = ?',
            whereArgs: [id],
          );
        } catch (err) {
          await db.update(
            'outbox',
            {'error': err.toString()},
            where: 'id = ?',
            whereArgs: [id],
          );
          // Conservamos orden y UUID. Nunca descartamos mensajes pendientes.
          break;
        }
      }
    } catch (_) {
      // El temporizador reintenta; no modifica ni elimina registros.
    } finally {
      _syncing = false;
    }
  }
}
