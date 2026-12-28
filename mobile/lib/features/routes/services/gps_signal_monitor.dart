enum GpsSignal { waiting, stable, delayed, interrupted }

class GpsSignalMonitor {
  DateTime? _lastReceived;
  int _interruptions = 0;
  int _maximumGapMs = 0;

  int get interruptions => _interruptions;
  int get maximumGapMs => _maximumGapMs;

  void reset() {
    _lastReceived = null;
    _interruptions = 0;
    _maximumGapMs = 0;
  }

  void register(DateTime receivedAt) {
    final previous = _lastReceived;

    if (previous != null) {
      final gap = receivedAt.difference(previous).inMilliseconds;

      if (gap > _maximumGapMs) {
        _maximumGapMs = gap;
      }

      if (gap > 15000) {
        _interruptions++;
      }
    }

    _lastReceived = receivedAt;
  }

  int secondsWithoutSignal(DateTime now) {
    final last = _lastReceived;

    if (last == null) return 0;

    final seconds = now.difference(last).inSeconds;

    return seconds < 0 ? 0 : seconds;
  }

  GpsSignal status(DateTime now) {
    if (_lastReceived == null) {
      return GpsSignal.waiting;
    }

    final seconds = secondsWithoutSignal(now);

    if (seconds <= 5) return GpsSignal.stable;
    if (seconds <= 15) return GpsSignal.delayed;

    return GpsSignal.interrupted;
  }
}
