import 'package:geolocator/geolocator.dart';

class GpsCalibrationService {
  static const double requiredAccuracy = 15;
  static const Duration timeout = Duration(seconds: 45);

  // Verificamos que la coordenada sea reciente y tenga buena precision.
  static bool isValid(Position position) {
    final age = DateTime.now().difference(position.timestamp);

    return position.accuracy.isFinite &&
        position.accuracy > 0 &&
        position.accuracy <= requiredAccuracy &&
        age.abs() <= const Duration(seconds: 10);
  }

  Future<Position> calibrate() async {
    final stream = Geolocator.getPositionStream(
      locationSettings: AndroidSettings(
        accuracy: LocationAccuracy.best,
        distanceFilter: 0,
        intervalDuration: const Duration(seconds: 1),
      ),
    );

    return stream.firstWhere(isValid).timeout(timeout);
  }
}
