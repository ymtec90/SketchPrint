---
name: slicer-export-validation
description: >-
  Use this skill when implementing or updating the manufacturing bridge in
  SketchPrint: manifold/watertight validation, 3MF/STL/STEP export, tessellation
  settings, or cross-platform slicer discovery and launching (PrusaSlicer,
  OrcaSlicer, Bambu Studio, Cura).
---

# Exportação para Fabricação, Slicers e Validador Manifold

Use esta skill ao trabalhar em `sketchprint/geometry/manifold_check.py` e `sketchprint/export/` (`RF-023`, `RNF-003`, `RNF-009` do `docs/PRD.md`).

## Pipeline Obrigatório de Exportação

1. **Validação Pré-Exportação (`manifold_check.py`)**:
   - Antes de gerar `3MF`/`STL` ou enviar ao slicer, valide cada objeto selecionado (ou visível quando nada selecionado):
     - Possui `.Shape` não nulo.
     - `shape.isValid()` é `True`.
     - Contém ao menos 1 sólido e todos os shells são fechados (`shell.isClosed()` / `shape.isClosed()`).
     - Identifique arestas nuas (*naked edges* — arestas pertencentes a apenas 1 face) e retorne lista de `Part.Edge` problemáticas para destaque visual na viewport.
2. **Exportação Multi-Formato (`exporter.py`)**:
   - **3MF**: exportar preservando unidades em `mm`, múltiplos sólidos/grupos e cores atribuídas quando disponível na API do FreeCAD (`Mesh` / `3MF` exporter).
   - **STL Binário**: aplicar tesselação controlada por deflexão linear (`0.01–0.1 mm`) e angular (`5°–15°`) configuráveis nas preferências (`FreeCAD.ParamGet`), evitando facetas grosseiras em curvas analíticas.
   - **STEP**: exportar `Part.export` / `Import` preservando curvas e superfícies analíticas exatas (sem tesselação).
   - Nunca usar caminhos hardcoded como `/tmp`; utilizar `tempfile.gettempdir()` / `tempfile.TemporaryDirectory()` de forma multiplataforma (`RNF-003`).
3. **Descoberta Multiplataforma de Fatiadores (`slicer_registry.py`)**:
   - Perfis suportados: **PrusaSlicer**, **OrcaSlicer**, **Bambu Studio**, **UltiMaker Cura** e caminho customizado definido pelo usuário.
   - **Linux**: `shutil.which(...)`, caminhos comuns de AppImage/Flatpak (`flatpak run ...`).
   - **macOS**: bundles em `/Applications/<App>.app/Contents/MacOS/<Binary>` e `~/Applications/...`.
   - **Windows**: `Program Files`, `Program Files (x86)`, `LOCALAPPDATA` e registro/`PATH`.
   - Invocação sempre assíncrona via `subprocess.Popen` sem bloquear a thread da GUI Qt; fallback seguro para aplicativo padrão do SO quando o slicer configurado não for encontrado.

## Verificação

- Executar `tests/test_export_manifold.py` via `FreeCADCmd`:
  - Sólido fechado passa no validador com zero arestas nuas (inclusive *seam edges* periódicas de cilindros/esferas).
  - Sólido com 1 face removida falha no validador retornando exatamente as arestas abertas da borda.
  - Arquivos `STL`, `3MF` e `STEP` são gerados em diretório temporário com tamanho > 0 e geometria válida.

## Empacotamento e Release (`package.xml` + `.github/workflows/release.yml`)

- O manifesto [`package.xml`](../../../package.xml) (`Format 1`, `xmlns="https://wiki.freecad.org/Package_Metadata"`) e [`pyproject.toml`](../../../pyproject.toml) devem manter paridade exata de versão com [`sketchprint/__init__.py`](../../../sketchprint/__init__.py), [`__init__.py`](../../../__init__.py) e a entrada `## [<versão>]` em [`CHANGELOG.md`](../../../CHANGELOG.md).
- Para publicar novas versões (`2.0.1`, `2.1.0`, etc.), envie a tag junto com a `main` (`git push origin main --follow-tags`) ou apenas o bump de versão na `main`: [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) cria/envia a tag anotada quando nova (preservando tags existentes como `2.0.0`), valida a paridade + `tests/` e publica a GitHub Release com as notas do `CHANGELOG.md`.
