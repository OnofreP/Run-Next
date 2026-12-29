import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';

import '../field/field_sync.dart';

class StationHttpFailure implements Exception {
  final int status;
  final String message;
  const StationHttpFailure(this.status, this.message);

  @override
  String toString() => 'HTTP $status: $message';
}

class StationTransport {
  static Future<Map<String, dynamic>> request({
    required String address,
    required String pin,
    required String path,
    String? secret,
    Map<String, dynamic>? body,
  }) async {
    final uri = FieldSync.validateAddress(address).replace(path: path);
    final expected = FieldSync.normalizePin(pin);
    final client = HttpClient(
      context: SecurityContext(withTrustedRoots: false),
    );
    client.connectionTimeout = const Duration(seconds: 3);
    client.findProxy = (_) => 'DIRECT';
    client.badCertificateCallback = (cert, host, port) {
      final time = DateTime.now();
      return host == uri.host &&
          port == uri.port &&
          !time.isBefore(cert.startValidity) &&
          !time.isAfter(cert.endValidity) &&
          sha256.convert(cert.der).toString() == expected;
    };
    try {
      return await (() async {
        final req = await client.openUrl(body == null ? 'GET' : 'POST', uri);
        req.followRedirects = false;
        if (secret != null) {
          req.headers.set(HttpHeaders.authorizationHeader, 'Bearer $secret');
        }
        if (body != null) {
          req.headers.contentType = ContentType.json;
          req.write(jsonEncode(body));
        }
        final response = await req.close();
        final raw = await response.transform(utf8.decoder).join();
        final dynamic decoded = jsonDecode(raw);
        if (decoded is! Map) {
          throw const FormatException('Respuesta del núcleo no válida');
        }
        final result = Map<String, dynamic>.from(decoded);
        if (response.statusCode != 200) {
          final detail = result['detail'];
          throw StationHttpFailure(
            response.statusCode,
            detail is String ? detail : 'Operación rechazada',
          );
        }
        return result;
      })().timeout(const Duration(seconds: 12));
    } finally {
      client.close(force: true);
    }
  }
}
