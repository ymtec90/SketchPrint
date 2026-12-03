# Changelog

Todas as mudanças notáveis do **SketchPrint Workbench** são documentadas neste arquivo, seguindo o padrão [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e versionamento semântico.

---

## [2.0.1] - 2026-12-02

### Adicionado
- **SketchPrint Icon System `64×64` Dual-Theme (Milestone M7)**: 50 ícones SVG dedicados (`SketchPrint.svg` + 49 `SP_*.svg`) com contorno `#0F172A` legível nos temas Claro e Escuro do FreeCAD e HiDPI, além da atualização dos 3 aliases legados (`QuickDraw.svg`, `PushPull.svg`, `PrintExport.svg`) para `64×64`.
- **Mapeamento 1-para-1 em Comandos, Árvore e Painéis**: todos os comandos das 5 toolbars passam a exibir ícones exclusivos (`SP_*.svg`); proxies da *Tree View* (`Solid`, `Group`, `ComponentDef`, `ComponentInstance`, `Guide`, `Dimension3D`) e painéis (`Entity Info`, `Tags`, `Materiais`) ganham ícones dedicados.
- **Cursores Contextuais & Badges (`RF-202`)**: novo módulo `sketchprint/viewport/cursors.py` (`CursorManager`, `CursorBadge`) integrado ao `WorkbenchController` para renderização HiDPI com *badges* dinâmicos (`+` cópia, cadeado trava, conta-gotas, suavizar) isolados à viewport 3D.
- **Auditoria de Ícones & PRD `v2.1.0`**: nova suíte [`tests/test_icons_compliance.py`](tests/test_icons_compliance.py) validando `viewBox="0 0 64 64"`, tamanho `<= 12 KB`, contraste Dual-Theme e mapeamento 1-para-1 no CI; especificação formal da série `v2.1.0` publicada em [`docs/PRD_v2.1.md`](docs/PRD_v2.1.md).

---

## [2.0.0] - 2026-12-02

### Adicionado
- **Motor B-Rep Direto (OpenCASCADE)**: `SketchPrint::Solid` (`Part::FeaturePython`) sem empilhamento oculto de `Part::Extrusion` / `Part::Fuse` / `Part::Cut`, com propagação de materiais por face (`FaceMaterials`) e compatibilidade `.FCStd` sem o addon instalado.
- **Motor de Inferência 3D & Overlays Coin3D**: `SnapEngine`, `SpatialIndex`, snaps coloridos por prioridade (*Endpoint*, *Midpoint*, *Intersection*, *On Edge*, *Center*, *Quadrant*, *On Face*, *From-Point dwell*, *Parallel/Perpendicular/Tangent*), travas por `Shift`/setas e `OverlayManager` higienizado.
- **Value Control Box (VCB) & Transações Atômicas**: parser com `FreeCAD.Units` (métrico, imperial, frações, pares 2D, arrays `*N` / `/N`, polígonos `Ns`, ângulos, espelho `-1`), ajuste pós-operação (*Post-Adjust*) e isolamento de atalhos de 1 tecla na Viewport 3D via `ViewportShortcutFilter`.
- **Ferramentas de Desenho Direto**: `Selecionar (Space)`, `Linha (L)`, `Retângulo (R)`, `Retângulo Rotacionado`, `Círculo (C)` e `Arco 2pt/3pt (A)` gerando curvas analíticas reais (`Part.Circle`, `Part.ArcOfCircle`), `Polígono` e `Offset (F)` com *face imprinting/splitting* e auto-fechamento de loops.
- **Push/Pull & Edição 3D Core**: `Push/Pull (P)` ao vivo com furo passante automático, duplo clique para repetir, `Ctrl`/`Alt` para nova face e guarda de face curva; `Borracha (E)` com cura coplanar e `Shift` suave/oculto; `Mover/Copiar (M)` com arrays lineares `*N` e `/N`.
- **Transformações Avançadas, Varredura & Booleanas**: `Rotacionar/Copiar (Q)` com arrays radiais, `Escalar (S)` com bounding box de 26 alças e espelho `-1`, `Follow Me` (`MakePipeShell`), `Fillet` / `Chamfer` direto e Booleanas (`Union`, `Subtract`, `Intersect`, `Trim`).
- **Organização, Guias & Acabamento**: `SketchPrint::Group`, `ComponentDef` + instâncias sincronizadas `App::Link` (`Make Component (G)`, `Make Unique`, `Explode` com imprinting), `ContextStack` (*in-place*), `Trena (T + rescale)`, `Transferidor`, `Cotas 3D`, `Tags` desacopladas, `Balde de Tinta (B + Alt conta-gotas)` e painéis `Entity Info`, `Tags` e `Materiais`.
- **Ponte de Fabricação (`RF-023`) & `QuickSketch` (`RF-024`)**: validador *manifold* com detecção de arestas abertas e suporte a *seam edges* periódicas, exportação **3MF** (multi-peça em milímetros com cores `basematerials`), **STL Binário** (deflexão linear/angular configurável) e **STEP** analítico, descoberta multiplataforma de fatiadores (**OrcaSlicer**, **PrusaSlicer**, **Bambu Studio**, **UltiMaker Cura**, customizado) e ponte com `Sketcher::SketchObject`.
- **Navegação, Preferências, i18n & Padrões FreeCAD**: preset opcional **SketchUp Navigation**, diálogo de preferências, suporte bilíngue `pt_BR` / `en_US` (`QT_TRANSLATE_NOOP` e `.ts`), layout *namespaced* PEP 420 `freecad/sketchprint/`, manifesto `package.xml` Format 1 e `pyproject.toml`.
- **Documentação & Suíte Headless**: 69 testes automatizados em `FreeCADCmd` cobrindo M1–M6, [`ARCHITECTURE.md`](ARCHITECTURE.md), [`CONTRIBUTING.md`](CONTRIBUTING.md) e roadmap em [`docs/future_steps.md`](docs/future_steps.md).

---

## [1.0.0] - 2026-08-13

### Adicionado
- Lançamento inicial do Workbench com comandos `QuickDraw`, `Push/Pull` modal e `Export to Slicer` (STL temporário para PrusaSlicer).
