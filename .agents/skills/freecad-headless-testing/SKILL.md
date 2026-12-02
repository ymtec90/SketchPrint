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
  /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -P . -c << 'EOF'
  import unittest, sys
  res = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover("tests"))
  sys.exit(0 if res.wasSuccessful() else 1)
  EOF
  ```

## CI/CD e Automação de Releases (`.github/workflows/`)

- **Integração Contínua (`.github/workflows/ci.yml`)**: roda automaticamente em `push` e `pull_request` na `main` (Linux, macOS e Windows) executando `python -m unittest discover -s tests -v`, o que valida parser VCB, inferência, descoberta de fatiadores, isolamento *headless* (`RNF-010`) e conformidade de `package.xml` / `pyproject.toml` / PEP 420.
- **Publicação Automática de Tags e Releases (`.github/workflows/release.yml`)**:
  - Disparada em `push` para `main` quando há bump em `package.xml`/`pyproject.toml`/`sketchprint/__init__.py`/`__init__.py` (criando e enviando automaticamente a tag anotada se ainda não existir — ignorando tags já publicadas como `2.0.0`), por push direto de tag semântica (`X.Y.Z`, `vX.Y.Z` ou `git push origin main --follow-tags`) ou via `workflow_dispatch`.
  - Exige paridade exata de versão entre a tag Git, `<version>` em `package.xml`, `version` em `pyproject.toml`, `__version__` em `sketchprint/__init__.py` e `__init__.py`.
  - Roda `tests/`, extrai a seção `## [<versão>]` de `CHANGELOG.md` e publica/atualiza a GitHub Release via `gh release create` / `gh release edit`.
