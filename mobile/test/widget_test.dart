import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:run_next/main.dart';

void main() {
  testWidgets('Run Next muestra el centro de operaciones', (tester) async {
    await tester.pumpWidget(const ProviderScope(child: RunNextApp()));

    await tester.pumpAndSettle();

    expect(find.text('Centro de operaciones'), findsOneWidget);

    expect(find.text('Registrar recorrido'), findsOneWidget);

    expect(find.text('Cronometraje'), findsOneWidget);
  });
}
