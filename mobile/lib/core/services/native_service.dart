import 'package:flutter/services.dart';

class NativeService {
  static const _channel = MethodChannel('com.runnext/native');

  static Future<int> monotonicTime() async {
    final value = await _channel.invokeMethod<int>('monotonicTime');

    if (value == null) {
      throw StateError('Reloj nativo no disponible');
    }

    return value;
  }

  static Future<void> keepScreenOn(bool enabled) async {
    await _channel.invokeMethod<bool>('keepScreenOn', {'enabled': enabled});
  }
}
