import 'package:flutter/services.dart';

class NativeGpsService {
  static const _channel = MethodChannel('com.runnext/native');

  // Solicitamos el inicio del servicio nativo.
  Future<void> start() async {
    await _channel.invokeMethod<bool>('startNativeGps');
  }

  // Detenemos la captura nativa.
  Future<void> stop() async {
    await _channel.invokeMethod<bool>('stopNativeGps');
  }

  // Consultamos el estado real del servicio.
  Future<Map<String, Object?>> status() async {
    final data = await _channel.invokeMapMethod<String, Object?>(
      'nativeGpsStatus',
    );

    return data ?? {};
  }
}
