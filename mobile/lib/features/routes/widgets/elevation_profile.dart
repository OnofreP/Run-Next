import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

class ElevationProfile extends StatelessWidget {
  final List<Map<String, Object?>> points;

  const ElevationProfile({super.key, required this.points});

  @override
  Widget build(BuildContext context) {
    final values = points
        .map((p) => (p['altitude'] as num?)?.toDouble())
        .whereType<double>()
        .where((v) => v.isFinite)
        .toList();

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Perfil de elevacion',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 16),
            if (values.length < 2)
              const Text('Esperando coordenadas GPS')
            else ...[
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text('Min: ${values.reduce(math.min).round()} m'),
                  Text('Max: ${values.reduce(math.max).round()} m'),
                ],
              ),
              const SizedBox(height: 12),
              SizedBox(
                height: 140,
                width: double.infinity,
                child: CustomPaint(painter: _ElevationPainter(values)),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _ElevationPainter extends CustomPainter {
  final List<double> values;

  _ElevationPainter(this.values);

  @override
  void paint(Canvas canvas, Size size) {
    final minimum = values.reduce(math.min);
    final maximum = values.reduce(math.max);
    final range = math.max(maximum - minimum, 1.0);

    final line = Path();

    for (int i = 0; i < values.length; i++) {
      final x = i / (values.length - 1) * size.width;
      final y =
          size.height -
          8 -
          ((values[i] - minimum) / range) * (size.height - 16);

      if (i == 0) {
        line.moveTo(x, y);
      } else {
        line.lineTo(x, y);
      }
    }

    final area = Path.from(line)
      ..lineTo(size.width, size.height)
      ..lineTo(0, size.height)
      ..close();

    canvas.drawPath(area, Paint()..color = const Color(0x22B5F536));

    canvas.drawPath(
      line,
      Paint()
        ..color = const Color(0xFFB5F536)
        ..strokeWidth = 2
        ..style = PaintingStyle.stroke,
    );
  }

  @override
  bool shouldRepaint(covariant _ElevationPainter oldDelegate) {
    return oldDelegate.values != values;
  }
}
