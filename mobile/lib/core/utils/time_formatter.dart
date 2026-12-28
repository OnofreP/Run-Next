class TimeFormatter {
  static String format(int milliseconds) {
    final duration = Duration(
      milliseconds: milliseconds < 0 ? 0 : milliseconds,
    );

    final hours = duration.inHours.toString().padLeft(2, '0');
    final minutes = (duration.inMinutes % 60).toString().padLeft(2, '0');
    final seconds = (duration.inSeconds % 60).toString().padLeft(2, '0');
    final millis = (duration.inMilliseconds % 1000).toString().padLeft(3, '0');

    return '$hours:$minutes:$seconds.$millis';
  }
}
