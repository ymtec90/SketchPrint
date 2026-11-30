---
name: freecad-headless-testing
description: >-
  Use this skill when writing, structuring, or running automated headless tests
  using FreeCADCmd / Python unittest / pytest to verify SketchPrint geometry,
  VCB parsing, inference spatial math, objects, or manufacturing export.
---

# Testes Headless no FreeCAD (`FreeCADCmd`)

Use esta skill sempre que criar ou validar testes em `tests/` (conforme Seção 11 e `RNF-010` do `docs/PRD.md`).

## Princípios

1. **Execução sem GUI**: todos os testes em `tests/` devem rodar sem depender de servidor gráfico (`FreeCADCmd` ou `python3` puro no caso de `test_vcb_parser.py`).
2. **Isolamento de módulos**: se um teste falhar com `ImportError: FreeCADGui`, significa que algum módulo de `geometry/`, `objects/` (lógica de dados), `export/` ou `vcb_parser` acoplou indevidamente à GUI — corrija o acoplamento em vez de mockar a GUI.
3. **Asserções Geométricas Reais**:
   - Não teste apenas "não lançou exceção". Verifique:
     - `shape.isValid()` e `shape.isClosed()`
     - `round(shape.Volume, 3)` igual ao volume analítico esperado
     - Contagem exata de `shape.Faces` e `shape.Edges` (ex.: após face splitting 1 face vira 2; após furo passante 6 faces viram 7 faces)
     - Tipo de superfície após Push/Pull de círculo (`Part.Cylinder` presente em `face.Surface`)
4. **Limpeza de Documentos**: crie um `FreeCAD.newDocument("TestDoc")` por caso de teste e feche com `FreeCAD.closeDocument(doc.Name)` em `tearDown` / `finally`.

## Comandos Padrão de Execução

- Testes de Python puro (ex.: VCB parser):
  ```bash
  python3 -m unittest discover -s tests -p "test_vcb*.py"
  ```
- Testes B-Rep e FreeCAD via `FreeCADCmd` (Linux/macOS/Windows):
  ```bash
  FreeCADCmd -c "import unittest, sys; sys.path.insert(0, '.'); res = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover('tests')); sys.exit(0 if res.wasSuccessful() else 1)"
  ```
- Em macOS com FreeCAD.app padrão:
  ```bash
  /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -c "import unittest, sys; sys.path.insert(0, '.'); res = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover('tests')); sys.exit(0 if res.wasSuccessful() else 1)"
  ```
