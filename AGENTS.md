# SketchPrint v2.0 — Constituição de Engenharia e Regras para Agentes

Este arquivo define as regras permanentes do workspace **SketchPrint** para todos os agentes e subagentes que atuam na evolução do addon da **v1.0.0** para a **v2.0.0** (Workbench de Modelagem Direta B-Rep estilo SketchUp para FreeCAD 1.0+).

Fonte de verdade de produto e arquitetura: [docs/PRD.md](docs/PRD.md).

---

## 1. Mapa do Repositório

### Base Atual (`v1.0.0` — Legado Estável)
- `Init.py` / `InitGui.py`: inicialização do FreeCAD e registro de `SketchPrintWorkbench`.
- `QuickDraw.py`: comando v1.0 para criar `Sketcher::SketchObject` ancorado (`FlatFace`) — base para o bridge `QuickSketch` (`RF-024`).
- `PushPull.py`: comando v1.0 modal (`QInputDialog` + `Part::Extrusion` + `Part::Fuse`/`Part::Cut`) — será substituído pelo `PushPullTool` interativo (`RF-009`).
- `PrintExport.py`: exportação STL + `PrusaSlicer` — será evoluído para o pipeline multiplataforma `3MF`/`STL`/`STEP` + Slicers configuráveis (`RF-023`).
- `package.xml`: manifesto oficial do Addon Manager (LGPL-2.1-or-later).
- `Resources/icons/`: ícones SVG das ferramentas.

### Arquitetura Alvo (`v2.0.0` — Conforme Seção 8.4 do PRD)
- `sketchprint/core/`: preferências (`FreeCAD.ParamGet`), transações (`Undo/Redo` + `PostAdjust`), `vcb_parser.py`, `units_helper.py`, `shortcut_filter.py`.
- `sketchprint/geometry/`: motor B-Rep direto puro (importável headless via `FreeCADCmd`) — `tolerances.py`, `face_utils.py`, `imprinting.py`, `push_pull_ops.py`, `healing.py`, `direct_transforms.py`, `sweep_fillet.py`, `booleans.py`, `manifold_check.py`.
- `sketchprint/objects/`: proxies `FeaturePython` (`SketchPrint::Solid`, `SketchPrint::Group`, `ComponentDef` + `App::Link`, `ContextStack`, `GuideLine`/`Dimension3D`, `TagManager`).
- `sketchprint/inference/`: `SnapEngine`, `SpatialIndex`, `Raycaster` B-Rep/Coin3D, tipos/cores/prioridades de inferência.
- `sketchprint/viewport/`: `OverlayManager` (`SoSeparator` temporário), marcadores screen-space, previews fantasma, gizmos (26 alças / transferidor) e preset opcional `SketchUp Navigation`.
- `sketchprint/tools/`: `InteractiveTool` (máquina de estados) e ferramentas `RF-001`..`RF-024`.
- `sketchprint/ui/`: `VCBWidget`, painéis `Entity Info`, `Tags`, `Materiais` e preferências Qt (`PySide6`).
- `sketchprint/export/`: descoberta multiplataforma de fatiadores, exportação `3MF`/`STL`/`STEP` e validador *manifold*.
- `freecad/sketchprint/`: pacote *namespaced* PEP 420 (sem `freecad/__init__.py`) compatível com FreeCAD Workbench Starter Kit.
- `.github/workflows/`: `ci.yml` (testes Python/conformidade multi-OS) e `release.yml` (publicação automática de GitHub Releases por tag semver).
- `tests/`: suíte headless (`FreeCADCmd`) e smoke tests.
- Documentação e empacotamento na raiz: `README.md`, `ARCHITECTURE.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `package.xml` (Format 1), `pyproject.toml`.

---

## 2. Invariantes Arquiteturais Inegociáveis

1. **Modelagem Direta B-Rep (Sem Histórico `PartDesign` Oculto)**
   - Todas as ferramentas de desenho e edição (`RF-002` a `RF-016`) devem operar diretamente sobre `Part.Shape` (OpenCASCADE) armazenado em `SketchPrint::Solid` (`Part::FeaturePython`).
   - **Nunca** empilhar cadeias `Part::Extrusion` + `Part::Fuse`/`Part::Cut` visíveis ou ocultas na árvore de objetos durante `Push/Pull` na v2.0.

2. **Curvas Analíticas Reais**
   - `Círculo` (`RF-005`) e `Arco` (`RF-006`) **devem** gerar `Part.Circle` / `Part.ArcOfCircle` analíticos exatos (zero facetas no STEP/STL).
   - Geometria poligonal facetada (`Ns`) pertence exclusivamente à ferramenta `Polígono` (`RF-007`).

3. **Separação Headless vs. GUI (`RNF-010`)**
   - Módulos em `sketchprint/geometry/`, `sketchprint/core/vcb_parser.py` e `sketchprint/export/` **não devem** importar `FreeCADGui`, `PySide6` ou `pivy` no topo do arquivo; devem rodar limpos em `FreeCADCmd` sem servidor gráfico.

4. **Atomicidade de Transações e `PostAdjust` (`RNF-006`)**
   - Toda modificação de documento deve usar `doc.openTransaction(...)`, `doc.commitTransaction()` e `doc.abortTransaction()` em caso de erro.
   - Operações dimensionais devem suportar ajuste pós-operação via VCB dentro do mesmo passo lógico de `Undo`.

5. **Higiene do Scenegraph Coin3D/Pivy**
   - Gráficos temporários (previews, linhas de inferência, marcadores, gizmos) devem ficar isolados em um único `SoSeparator` gerenciado pelo `OverlayManager`, com limpeza garantida em blocos `try ... finally` ao sair ou cancelar qualquer ferramenta.

6. **Isolamento de Atalhos e `PySide6` Multiplataforma (`RNF-003`, `RNF-004`)**
   - Usar exclusivamente `PySide6` para UI Qt (FreeCAD 1.0+ / Python 3.10+).
   - Nunca usar caminhos hardcoded como `/tmp`; usar `tempfile` / `pathlib` / `QStandardPaths`.
   - Atalhos de 1 tecla (`Space`, `L`, `R`, `C`, `A`, `F`, `P`, `M`, `Q`, `S`, `E`, `T`, `B`, `G`) devem atuar **somente** quando o foco estiver na Viewport 3D (nunca quebrar `Space` na Tree View ou campos de texto).

7. **VCB e Unidades (`FreeCAD.Units`)**
   - Toda entrada numérica deve passar pelo parser formal da VCB (`FreeCAD.Units.Quantity`) respeitando separador decimal local e convertendo internamente para milímetros (`mm`), com tolerâncias de `1e-4 mm` (vértices) e `1e-5` (coplanaridade).

8. **Idioma e Documentação**
   - Interface de usuário deve usar `QT_TRANSLATE_NOOP` (`pt_BR` e `en_US`). Comentários, docstrings e testes seguem código claro e objetivo.

---

## 3. Guia de Delegação (Subagentes e Skills)

Ao trabalhar neste repositório, utilize os **6 skills** em `.agents/skills/` e os **5 subagentes especialistas** em `.agents/plugins/sketchprint-agents/agents/`:

### Skills Disponíveis (`.agents/skills/`)
- `brep-direct-modeling`: algoritmos OpenCASCADE (`imprinting`, `Push/Pull`, furo passante, `healing`, `Follow Me`, `Offset`, `Fillet`, booleanas e tolerâncias).
- `coin3d-inference-engine`: `SnapEngine`, `SpatialIndex`, `Raycaster`, travas `Shift`/setas, *From-Point tracking* e `OverlayManager` em `pivy.coin`.
- `vcb-and-interactive-tools`: parser `FreeCAD.Units`, `PostAdjust`, máquina de estados `InteractiveTool` e `QEventFilter` isolado na viewport.
- `groups-components-context`: `SketchPrint::Solid`, `SketchPrint::Group`, `ComponentDef` + `App::Link`, `ContextStack`, `Tags` e `FaceMaterials`.
- `slicer-export-validation`: validador *manifold*, exportação `3MF`/`STL`/`STEP` e descoberta multiplataforma de slicers (`PrusaSlicer`, `OrcaSlicer`, `Bambu Studio`, `Cura`).
- `freecad-headless-testing`: padrões para escrever e rodar testes unitários headless via `FreeCADCmd` / `pytest`.

### Subagentes Especialistas (`.agents/plugins/sketchprint-agents/agents/`)
- `sketchprint-geometry-engineer`: dono de `sketchprint/geometry/` (`RF-002`..`RF-016` núcleo B-Rep).
- `sketchprint-viewport-engineer`: dono de `sketchprint/inference/` e `sketchprint/viewport/`.
- `sketchprint-tools-engineer`: dono de `sketchprint/core/` e `sketchprint/tools/` (`VCB`, `InteractiveTool`, ferramentas interativas).
- `sketchprint-ui-export-engineer`: dono de `sketchprint/objects/`, `sketchprint/ui/`, `sketchprint/export/`, `freecad/sketchprint/`, `InitGui.py`, `package.xml`, `pyproject.toml`, `CHANGELOG.md` e `.github/workflows/release.yml`.
- `sketchprint-qa-reviewer`: revisão arquitetural contra `docs/PRD.md`, escrita/execução de `tests/` headless, validação de `ci.yml`/`release.yml` (paridade de versão) e critérios de aceite por Milestone (`M1`–`M6`).

---

## 4. Fluxo de Trabalho por Milestone e Definição de Pronto

1. Consulte o Milestone alvo (`M1` a `M6`) na **Seção 12** de [docs/PRD.md](docs/PRD.md) e no tracking do [README.md](README.md).
2. Leia o(s) skill(s) relevante(s) em `.agents/skills/` antes de escrever código.
3. Implemente mudanças pequenas, testáveis headless sempre que forem de lógica/geometria/exportação/VCB.
4. **Definição de Pronto (DoD) e Release**:
   - Todos os critérios de aceite dos `RF-xxx` e `RNF-xxx` do escopo atendidos.
   - Nenhum import de GUI dentro de `sketchprint/geometry/`, `sketchprint/export/` ou `vcb_parser.py`.
   - Suíte `tests/` aplicável executada e aprovada sem erros após a última edição (`FreeCADCmd` e Python puro).
   - Para releases: manter paridade de versão entre a tag Git, `package.xml`, `pyproject.toml`, `sketchprint/__init__.py`, `__init__.py` e a seção `## [<versão>]` em `CHANGELOG.md`; nas próximas publicações, sempre criar/enviar a tag correspondente (`git push origin main --follow-tags` ou `git push origin <tag>`) — o workflow `.github/workflows/release.yml` também cria e envia automaticamente a tag caso os arquivos de versão avancem na `main` sem tag prévia, publicando a GitHub Release.
