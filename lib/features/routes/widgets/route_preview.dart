import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

class RoutePreview extends StatelessWidget {
  final List<Map<String, Object?>> points;

  const RoutePreview({super.key, required this.points});

  @override
  Widget build(BuildContext context) {
    return Container(
      height: 240,
      decoration: BoxDecoration(
        color: const Color(0xFF1D242C),
        borderRadius: BorderRadius.circular(20),
      ),
      child: points.length < 2
          ? const Center(child: Text('Esperando coordenadas GPS'))
          : CustomPaint(
              painter: _RoutePainter(points),
              child: const SizedBox.expand(),
            ),
    );
  }
}

class _RoutePainter extends CustomPainter {
  final List<Map<String, Object?>> points;

  _RoutePainter(this.points);

  @override
  void paint(Canvas canvas, Size size) {
    final grid = Paint()
      ..color = const Color(0xFF303943)
      ..strokeWidth = 0.5;

    for (double x = 0; x < size.width; x += 30) {
      canvas.drawLine(Offset(x, 0), Offset(x, size.height), grid);
    }

    for (double y = 0; y < size.height; y += 30) {
      canvas.drawLine(Offset(0, y), Offset(size.width, y), grid);
    }

    final referenceLat = (points.first['latitude'] as num).toDouble();

    final correction = math.cos(referenceLat * math.pi / 180);

    final coordinates = points.map((point) {
      return Offset(
        (point['longitude'] as num).toDouble() * correction,
        -(point['latitude'] as num).toDouble(),
      );
    }).toList();

    final minX = coordinates.map((p) => p.dx).reduce(math.min);
    final maxX = coordinates.map((p) => p.dx).reduce(math.max);
    final minY = coordinates.map((p) => p.dy).reduce(math.min);
    final maxY = coordinates.map((p) => p.dy).reduce(math.max);

    final rangeX = math.max(maxX - minX, 0.000001);
    final rangeY = math.max(maxY - minY, 0.000001);

    final scale = math.min(
      (size.width - 40) / rangeX,
      (size.height - 40) / rangeY,
    );

    Offset project(Offset point) {
      return Offset(
        (point.dx - minX) * scale + (size.width - rangeX * scale) / 2,
        (point.dy - minY) * scale + (size.height - rangeY * scale) / 2,
      );
    }

    final first = project(coordinates.first);
    final last = project(coordinates.last);

    final path = Path()..moveTo(first.dx, first.dy);

    for (final coordinate in coordinates.skip(1)) {
      final point = project(coordinate);
      path.lineTo(point.dx, point.dy);
    }

    canvas.drawPath(
      path,
      Paint()
        ..color = const Color(0xFFB5F536)
        ..strokeWidth = 3
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round
        ..style = PaintingStyle.stroke,
    );

    canvas.drawCircle(first, 5, Paint()..color = const Color(0xFFB5F536));

    canvas.drawCircle(last, 6, Paint()..color = const Color(0xFF60A5FA));
  }

  @override
  bool shouldRepaint(covariant _RoutePainter oldDelegate) {
    return oldDelegate.points != points;
  }
}
