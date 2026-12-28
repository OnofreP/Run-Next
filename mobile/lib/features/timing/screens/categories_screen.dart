import 'package:material_ui/material_ui.dart';

import '../services/category_service.dart';

class CategoriesScreen extends StatefulWidget {
  final String raceId;

  const CategoriesScreen({super.key, required this.raceId});

  @override
  State<CategoriesScreen> createState() => _CategoriesScreenState();
}

class _CategoriesScreenState extends State<CategoriesScreen> {
  final _service = CategoryService();

  final _name = TextEditingController();
  final _from = TextEditingController();
  final _to = TextEditingController();

  late Future<List<Map<String, Object?>>> _categories;

  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _categories = _service.getCategories(widget.raceId);
  }

  @override
  void dispose() {
    _name.dispose();
    _from.dispose();
    _to.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (_busy) return;

    setState(() => _busy = true);

    try {
      await _service.createCategory(
        raceId: widget.raceId,
        name: _name.text,
        bibFrom: CategoryService.parseBib(_from.text),
        bibTo: CategoryService.parseBib(_to.text),
      );

      if (!mounted) return;

      _name.clear();
      _from.clear();
      _to.clear();

      setState(() {
        _categories = _service.getCategories(widget.raceId);
      });
    } catch (error) {
      if (!mounted) return;

      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(error.toString())));
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Categorias')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Text(
            'Rangos de dorsales',
            style: TextStyle(fontSize: 26, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 16),
          FutureBuilder<List<Map<String, Object?>>>(
            future: _categories,
            builder: (context, snapshot) {
              if (snapshot.hasError) {
                return Text('${snapshot.error}');
              }

              if (!snapshot.hasData) {
                return const Center(child: CircularProgressIndicator());
              }

              final rows = snapshot.data!;

              if (rows.isEmpty) {
                return const Text('Sin categorias configuradas');
              }

              return Column(
                children: [
                  for (final row in rows)
                    Card(
                      child: ListTile(
                        leading: const Icon(Icons.groups),
                        title: Text('${row['name']}'),
                        subtitle: Text(
                          "Dorsales ${row['bib_from']} - ${row['bib_to']}",
                        ),
                        trailing: Text(
                          '${(row['bib_to'] as int) - (row['bib_from'] as int) + 1}',
                        ),
                      ),
                    ),
                ],
              );
            },
          ),
          const SizedBox(height: 24),
          const Text(
            'Agregar categoria o rango',
            style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _name,
            enabled: !_busy,
            decoration: const InputDecoration(
              labelText: 'Nombre de la categoria',
            ),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _from,
                  enabled: !_busy,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(
                    labelText: 'Dorsal inicial',
                  ),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: TextField(
                  controller: _to,
                  enabled: !_busy,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(labelText: 'Dorsal final'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          FilledButton.icon(
            onPressed: _busy ? null : _save,
            icon: const Icon(Icons.add),
            label: const Text('AGREGAR CATEGORIA'),
          ),
        ],
      ),
    );
  }
}
