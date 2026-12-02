# Arquitetura e Estrutura do Projeto — SketchPrint v2.0

Este documento detalha a organização modular do **SketchPrint v2.0**, alinhada ao manual oficial de criação de Workbenches do FreeCAD, ao **FreeCAD Workbench Starter Kit** (`freecad.<addon>`) e às diretrizes do **FreeCAD Addon Academy** para indexação no Addon Manager.

Especificação completa de produto e requisitos: [`docs/PRD.md`](docs/PRD.md).

---

## 1. Visão em Camadas

```mermaid
flowchart TD
    ENTRY["Init.py / InitGui.py + freecad/sketchprint/init_gui.py"] --> CTRL["WorkbenchController (ciclo de vida, toolbars, docks, filtro)"]
    CTRL --> UI["sketchprint/ui/ (VCBWidget, EntityInfo, Tags, Materiais, Preferences)"]
    CTRL --> SM["sketchprint/tools/ (InteractiveTool State Machine & Comandos)"]
    SM --> INF["sketchprint/inference/ (SnapEngine, SpatialIndex, Raycaster)"]
    SM --> VIEW["sketchprint/viewport/ (OverlayManager Coin3D, Previews, SketchUp Nav)"]
    SM --> TX["sketchprint/core/ (TransactionManager, PostAdjust, VCB Parser, i18n)"]
    TX --> BREP["sketchprint/geometry/ (OCCT B-Rep Headless: Imprinting, Push/Pull, Healing, Manifold)"]
    BREP --> OBJ["sketchprint/objects/ (SketchPrint::Solid, Group, ComponentDef/App::Link, Tags, Guias)"]
    OBJ --> EXP["sketchprint/export/ (Validador Manifold, 3MF/STL/STEP, Slicers Multiplataforma)"]
```

---

## 2. Estrutura de Diretórios

```text
SketchPrint/
├── Init.py                              # Shim console/headless para Mod/SketchPrint
├── InitGui.py                           # Shim GUI para Mod/SketchPrint (delegando ao namespace)
├── __init__.py                          # Metadados raiz do addon (v2.0.0)
├── package.xml                          # Manifesto oficial FreeCAD Package Metadata Format 1
├── pyproject.toml                       # Empacotamento Python moderno (PEP 517/621)
├── LICENSE                              # Licença LGPL-2.1-or-later
├── README.md                            # Visão geral, instalação, atalhos e release v2.0.0
├── ARCHITECTURE.md                      # Este documento
├── CONTRIBUTING.md                      # Guia de colaboração, invariantes e execução de testes
├── AGENTS.md                            # Regras permanentes para desenvolvimento assistido por IA
├── PrintExport.py / PushPull.py / QuickDraw.py  # Wrappers de compatibilidade v1.0.0
├── freecad/                             # Namespace package PEP 420 (sem __init__.py!)
│   └── sketchprint/
│       ├── __init__.py                  # Entry-point não-gráfico do pacote namespaced
│       └── init_gui.py                  # Definição oficial de SketchPrintWorkbench
├── Resources/
│   ├── icons/                           # Ícones SVG (SketchPrint.svg, QuickDraw.svg, PushPull.svg, PrintExport.svg)
│   └── translations/                    # Catálogos Qt Linguist (.ts) para pt_BR e en_US
├── docs/
│   └── PRD.md                           # Product Requirements Document completo (RF-001..RF-024 / RNF-001..010)
├── sketchprint/
│   ├── __init__.py                      # Helpers globais de pacote, ícones e i18n
│   ├── workbench_controller.py          # Coordenador do workbench, ToolManager, docks e SketchUp Nav
│   ├── core/
│   │   ├── i18n.py                      # Catálogo bilíngue pt_BR / en_US + registro Qt Linguist
│   │   ├── preferences.py               # Wrapper FreeCAD.ParamGet com fallback headless em memória
│   │   ├── shortcut_filter.py           # Filtro de atalhos de 1 tecla isolado na Viewport 3D
│   │   ├── transactions.py              # TransactionManager atômico (Undo/Redo) + PostAdjustSession
│   │   ├── units_helper.py              # Conversão/formatação locale-aware via FreeCAD.Units
│   │   └── vcb_parser.py                # Parser formal da Value Control Box (escalares, pares, arrays, ângulos)
│   ├── geometry/                        # Motor geométrico B-Rep puro (100% headless / FreeCADCmd)
│   │   ├── booleans.py                  # União, Subtração, Interseção e Trim com checagem manifold
│   │   ├── direct_transforms.py         # Move/Copy (*N, /N), Rotate radial e Scale/Mirror (-1)
│   │   ├── face_utils.py                # Coplanaridade, normais, comparação e busca de face oposta
│   │   ├── healing.py                   # Cura coplanar de faces (Borracha)
│   │   ├── imprinting.py                # Face splitting (BOPAlgo_Splitter/generalFuse), auto-loop e Offset2D
│   │   ├── manifold_check.py            # Validador estanque (incl. seam edges OCCT) e detecção de arestas nuas
│   │   ├── primitives.py                # Primitivas diretas (Retângulo, Círculo/Arco analíticos, Polígono)
│   │   ├── push_pull_ops.py             # Push/Pull direto (Fuse, Cut, furo passante automático, Ctrl)
│   │   ├── sweep_fillet.py              # Follow Me (MakePipeShell) e Fillet/Chamfer direto
│   │   └── tolerances.py                # Constantes geométricas (1e-4 mm / 1e-5)
│   ├── inference/                       # Motor de Inferência 3D (Snapping)
│   │   ├── raycaster.py                 # Picking B-Rep + projeção no plano de trabalho
│   │   ├── snap_engine.py               # Prioridades, From-Point dwell tracking e travas Shift/setas
│   │   ├── snap_types.py                # Tipos, cores e especificações visuais de inferência
│   │   └── spatial_index.py             # Índice espacial em cache de vértices, arestas e guias
│   ├── objects/                         # Proxies FeaturePython, Containers e Metadados
│   │   ├── component_proxy.py           # ComponentDef + instâncias App::Link + Make Unique / Explode
│   │   ├── context_manager.py           # ContextStack para edição in-place em Grupos/Componentes
│   │   ├── group_proxy.py               # SketchPrint::Group container isolado + Explode com imprinting
│   │   ├── guide_proxy.py               # GuideLine, GuidePoint e Dimension3D associativa
│   │   ├── solid_proxy.py               # SketchPrint::Solid (Part::FeaturePython) + FaceMaterials
│   │   └── tag_manager.py               # Gerenciador de Tags (visibilidade desacoplada e filtro de exportação)
│   ├── viewport/                        # Scenegraph Coin3D/Pivy e Navegação
│   │   ├── markers.py                   # Marcadores screen-space, linhas pontilhadas e tooltips
│   │   ├── navigation_preset.py         # Preset opcional SketchUp Navigation (Orbit/Pan/Zoom/Shift+Z)
│   │   ├── overlay_manager.py           # SoSeparator dedicado + destaque de arestas abertas + teardown seguro
│   │   └── preview_mesh.py              # Geometria fantasma e bounding box de 26 alças
│   ├── tools/                           # Máquina de estados InteractiveTool e comandos (RF-001..RF-024)
│   │   ├── base_tool.py                 # Base InteractiveTool + ToolManager
│   │   ├── select_tool.py               # Selecionar (Space) + caixa W-E/E-W
│   │   ├── line_tool.py / rect_tools.py / curve_tools.py / offset_tool.py
│   │   ├── push_pull_tool.py / eraser_tool.py / transform_tools.py
│   │   ├── follow_me_tool.py / fillet_tool.py / boolean_tools.py
│   │   ├── measure_tools.py             # Trena (T + rescale), Transferidor, Cotas 3D
│   │   ├── paint_tool.py                # Balde de Tinta (B + Alt conta-gotas) e comandos Grupo/Componente
│   │   ├── quick_sketch_bridge.py       # Bridge Sketcher (RF-024) -> Face Imprint
│   │   └── export_commands.py           # Comandos One-Click Export to Slicer, Export 3MF/STL/STEP e Manifold
│   ├── ui/                              # Widgets PySide6 (importação lazy)
│   │   ├── entity_info_panel.py / materials_panel.py / tags_panel.py
│   │   ├── preferences_page.py          # Diálogo de preferências v2.0 + snapshot headless
│   │   └── vcb_widget.py                # Caixa de Medidas (VCB) acoplada à Status Bar
│   └── export/                          # Ponte de Fabricação (headless)
│       ├── exporter.py                  # Exportadores 3MF (multi-peça + cores), Binary STL e STEP analítico
│       └── slicer_registry.py           # Descoberta Linux/macOS/Windows e launch assíncrono de slicers
└── tests/                               # Suíte automatizada headless (FreeCADCmd + Python)
    ├── test_vcb_parser.py
    ├── test_core_foundation.py
    ├── test_inference_engine.py
    ├── test_brep_imprinting.py
    ├── test_push_pull.py
    ├── test_transforms_booleans.py
    ├── test_components_tags.py
    └── test_export_manifold.py
```

---

## 3. Fluxos Arquiteturais Chave

- **Conformidade com o Padrão FreeCAD (Starter Kit & Addon Academy)**:
  - `freecad/sketchprint/` usa PEP 420 (sem `freecad/__init__.py`) para coexistir com os módulos oficiais `freecad.*` e suportar instalação via `pip`/Python (`pyproject.toml`).
  - `Init.py` e `InitGui.py` garantem carregamento transparente em `Mod/SketchPrint`.
  - `package.xml` segue o esquema oficial `https://wiki.freecad.org/Package_Metadata` (Format 1), com `freecadmin` `1.0.0`, URLs completas (`repository` na branch `main`, `readme`, `bugtracker`, `documentation`), ícone SVG e licença `LGPL-2.1-or-later`.
- **Portabilidade de Documentos `.FCStd` (`RNF-007`)**:
  - A geometria final é sempre persistida no `.Shape` padrão do `Part::FeaturePython`, utilizando `App::Part` para Grupos e `App::Link` nativo para instâncias de Componentes, permitindo abrir e exportar projetos mesmo em instalações do FreeCAD sem o addon.
- **Pipeline de Exportação 3MF / STL / STEP (`RF-023`)**:
  1. Coleta seleção ativa ou objetos visíveis filtrados por `TagManager` (excluindo `GuideLine`, `GuidePoint`, `Dimension3D` e definições mestras ocultas).
  2. Executa `validate_objects_manifold` (OpenCASCADE `isValid()`, `isClosed()`, volume positivo e contagem exata de incidência de arestas incluindo *seam edges* periódicas); caso encontre arestas abertas, bloqueia e destaca as arestas no `OverlayManager`.
  3. Exporta **3MF** (pacote ZIP em milímetros com múltiplos `<object>` e `<basematerials>` vindos de `FaceMaterials`/`MaterialOverride`), **STL Binário** (deflexão linear e angular configuráveis) ou **STEP** (preservando curvas analíticas exatas).
  4. Descobre slicers instalados (**OrcaSlicer**, **PrusaSlicer**, **Bambu Studio**, **UltiMaker Cura** ou executável customizado) em Linux, macOS e Windows e abre de forma assíncrona via `subprocess.Popen`.
