# PRD — SketchPrint v2.1 para FreeCAD

**Produto:** SketchPrint Workbench (`v2.1.0`)  
**Baseline:** SketchPrint `v2.0.0` (Milestones `M1`–`M6`)  
**Plataforma Alvo:** FreeCAD 1.0+ / 1.1+ (`PySide6`, Python 3.10+, OpenCASCADE, Coin3D/Pivy)  
**Sistemas Operacionais:** Linux, macOS e Windows  
**Licença:** LGPL-2.1-or-later  
**Repositório:** `https://github.com/ymtec90/SketchPrint`  
**Status do Documento:** Proposta para Aprovação e Implementação  
**Data:** 2026-12-02

---

## Sumário

1. [Resumo Executivo, Diagnóstico da Baseline `v2.0.0` e Visão da `v2.1.0`](#1-resumo-executivo-diagnóstico-da-baseline-v200-e-visão-da-v210)
2. [Personas e Jornadas End-to-End (`v2.1.0`)](#2-personas-e-jornadas-end-to-end-v210)
3. [Escopo, Priorização e Fora de Escopo (`v2.1.0` vs. `v2.2.0+`)](#3-escopo-priorização-e-fora-de-escopo-v210-vs-v220)
4. [Reformulação Completa da Iconografia e Identidade Visual (`SketchPrint Icon System v2.1`)](#4-reformulação-completa-da-iconografia-e-identidade-visual-sketchprint-icon-system-v21)
5. [Especificação Funcional Detalhada (`RF-201` a `RF-215`)](#5-especificação-funcional-detalhada-rf-201-a-rf-215)
6. [Arquitetura Técnica & Evolução Modular (`v2.1.0`)](#6-arquitetura-técnica--evolução-modular-v210)
7. [Requisitos Não-Funcionais (`RNF-201` a `RNF-208`)](#7-requisitos-não-funcionais-rnf-201-a-rnf-208)
8. [Casos de Borda, Riscos Técnicos e Mitigações](#8-casos-de-borda-riscos-técnicos-e-mitigações)
9. [Estratégia de Testes, QA e Critérios de Release (`v2.1.0`)](#9-estratégia-de-testes-qa-e-critérios-de-release-v210)
10. [Roadmap de Implementação por Milestones (`M7`–`M10`) & Delegação](#10-roadmap-de-implementação-por-milestones-m7m10--delegação)

---

## 1. Resumo Executivo, Diagnóstico da Baseline `v2.0.0` e Visão da `v2.1.0`

### 1.1 O Que Já Temos na Baseline `v2.0.0`

A versão **`v2.0.0`** consolidou a arquitetura fundamental de modelagem direta B-Rep estilo SketchUp dentro do FreeCAD 1.0+, entregando os Milestones `M1` a `M6` descritos em [`docs/PRD.md`](PRD.md) e validados por **69 testes automatizados** em `tests/`:

- **Motor B-Rep Direto (`sketchprint/geometry/`)**: operações puras e *headless* sobre `Part.Shape` (OpenCASCADE) sem empilhar histórico `PartDesign`/`Part::Extrusion`, cobrindo *face imprinting/splitting*, auto-fechamento de loops, curvas analíticas reais (`Part.Circle`, `Part.ArcOfCircle`), `Push/Pull` direto com furo passante automático, cura coplanar na Borracha, transformações diretas, `Follow Me` (`MakePipeShell`), `Fillet`/`Chamfer`, booleanas (`Union`, `Subtract`, `Intersect`, `Trim`) e validador *manifold*.
- **Motor de Inferência, VCB & Transações (`sketchprint/inference/`, `sketchprint/core/`, `sketchprint/viewport/`)**: `SnapEngine` + `SpatialIndex`, `OverlayManager` em `SoSeparator` higienizado, parser `FreeCAD.Units` + `PostAdjust` atômico e `ViewportShortcutFilter` isolando atalhos de 1 tecla na viewport 3D.
- **Organização & Ponte de Fabricação (`sketchprint/objects/`, `sketchprint/export/`, `sketchprint/ui/`)**: `SketchPrint::Solid`, `SketchPrint::Group` (`App::Part`), `ComponentDef` + instâncias sincronizadas `App::Link`, `ContextStack` (*in-place*), `Tags`, `FaceMaterials`, painéis `Entity Info`/`Tags`/`Materiais`, exportação `3MF` (multi-peça + cores), `STL` binário e `STEP`, descoberta multiplataforma de fatiadores (`OrcaSlicer`, `PrusaSlicer`, `Bambu Studio`, `Cura`) e bridge `QuickSketch`.
- **Empacotamento & Automação**: layout *namespaced* PEP 420 (`freecad/sketchprint/`), manifesto `package.xml` Format 1, `pyproject.toml`, workflows CI (`.github/workflows/ci.yml`) e Release automático (`.github/workflows/release.yml`).

### 1.2 Diagnóstico Objetivo das Lacunas Atuais

A auditoria técnica da baseline `v2.0.0` identifica **4 gargalos reais** que limitam tanto a experiência diária na GUI quanto o uso pleno do SketchPrint em projetos avançados de impressão 3D, mecânica, marcenaria e corte CNC/laser:

1. **Iconografia legada, repetitiva e sem suporte Dual-Theme (Light/Dark)**:
   - Atualmente `Resources/icons/` possui apenas **4 arquivos SVG** em `viewBox="0 0 24 24"` herdados da v1.0 (`SketchPrint.svg`, `QuickDraw.svg`, `PushPull.svg`, `PrintExport.svg`).
   - Os **35 comandos distintos** distribuídos nas 5 toolbars definidas em [`freecad/sketchprint/init_gui.py`](../freecad/sketchprint/init_gui.py) (mais o alias `SketchPrint_PrintExport`) reutilizam esses 4 ícones genéricos: mais de 18 comandos compartilham `SketchPrint.svg` (incluindo `Selecionar`, `Mover`, `Rotacionar`, `Escalar`, `Borracha`, `Fillet`, `Chamfer`, todas as 4 Booleanas, `Trena`, `Transferidor`, `Cotas 3D`, `Balde de Tinta`, `Grupo`, `Componente`, `Make Unique`, `Explode` e `Validar Manifold`), e 9 comandos compartilham `QuickDraw.svg`.
   - Na *Tree View*, os proxies `ViewProviderSketchPrintSolid` (`solid_proxy.py`) e `ViewProviderGuide` (`guide_proxy.py`) também retornam `SketchPrint.svg` indistintamente.
   - Os 4 SVGs atuais usam traços externos brancos (`stroke="#FFFFFF"`), perdendo contorno e legibilidade no tema claro padrão do FreeCAD, além de terem `viewBox="0 0 24 24"` abaixo do padrão `64×64` do FreeCAD Artwork Guidelines.
2. **Acoplamento interativo na Viewport GUI e compilação de traduções (`.qm`)**:
   - A máquina de estados `InteractiveTool` (`on_mouse_move`, `on_mouse_press`), `CoinRaycaster` e `OverlayManager` estão estruturados, porém falta a ponte explícita de eventos de mouse Coin3D/Pivy (`ViewportEventBridge` com `addEventCallbackPivy` para `SoLocation2Event` e `SoMouseButtonEvent`) ligada ao ciclo do `WorkbenchController` e à sincronização automática do `SpatialIndex` com o `ContextStack` ativo.
   - Os catálogos `Resources/translations/SketchPrint_pt_BR.ts` e `SketchPrint_en_US.ts` ainda precisam de cobertura integral para todas as ferramentas e geração binária `.qm` no fluxo de build/release.
3. **Bloqueio em Superfícies Curvas (`NonPlanarFaceError`) e ausência de `Shell 3D`**:
   - Em `PushPullTool.validate_face()` (`sketchprint/tools/push_pull_tool.py`) e `push_pull_ops.py`, qualquer face não-plana (cilíndrica, cônica, esférica, NURBS) é explicitamente rejeitada com `"Push/Pull em faces curvas previsto para v2.1"`.
   - Ainda não é possível desenhar contornos projetados diretamente sobre cascas cilíndricas ou carcaças arredondadas, nem transformar rapidamente um sólido fechado em casca de espessura uniforme (`Shell / makeThickness`).
4. **Lacuna de Fabricação 2D (Marcenaria, Corte Laser e Router CNC)**:
   - O SketchPrint v2.0 já modela móveis e gabinetes com `ComponentDef` + `App::Link` e `Tags`, mas não extrai Lista de Corte (BOM), não planifica peças para o plano XY, não exporta vetores `DXF`/`SVG` em escala `1:1` e não realiza *nesting* em chapas.

### 1.3 Visão do Produto (`v2.1.0`)

Elevar o **SketchPrint** de um MVP sólido para uma **estação completa de modelagem direta (plana + curva) e fabricação universal (Impressão 3D + Marcenaria + Corte Laser/CNC)** com **identidade visual própria e profissional** no FreeCAD 1.0+/1.1+.

#### Os 4 Pilares da `v2.1.0`

| Pilar | Foco | Valor Entregue |
| :--- | :--- | :--- |
| **1. SketchPrint Icon System v2.1** | Reformulação total dos ícones (`64×64` Dual-Theme) + Tree View + cursores contextuais | Zero ambiguidade visual nas 5 toolbars, leitura nítida em temas Light/Dark e HiDPI, distinção instantânea na árvore de objetos. |
| **2. Polimento GUI & Viewport Bridge** | `ViewportEventBridge` Coin3D, sync automático do `SpatialIndex`, i18n `.qm` completo | Experiência interativa fluida na GUI validada nas 4 jornadas reais em Linux, macOS e Windows. |
| **3. Modelagem Direta em Superfícies Curvas** | `Push/Pull` normal/radial/direcional em faces curvas, `Draw on Surface` e `Shell 3D` | Furos radiais, ressaltos em tubos/carcaças cilíndricas, cascas finas para impressão 3D e superfícies analíticas no `STEP`. |
| **4. Fabricação 2D, BOM & Nesting** | `CutList (BOM)` por `ComponentDef`, planificação XY, exportação `DXF`/`SVG` 1:1 e `Nesting 2D` | Fluxo contínuo de marcenaria, corte laser e router CNC aproveitando `Group`, `ComponentDef`, `App::Link` e `Tags`. |

### 1.4 Métricas de Sucesso (KPIs da `v2.1.0`)

- **Cobertura Iconográfica 1-para-1**: **100%** dos comandos de toolbar (40 comandos, incluindo os 5 novos da v2.1), **100%** dos proxies de árvore (6 tipos) e painéis (3 docks) com arquivo `.svg` exclusivo em `viewBox="0 0 64 64"` — **0** comandos usando ícone genérico compartilhado.
- **Legibilidade Dual-Theme & HiDPI**: contraste validado em `16×16`, `24×24`, `32×32` e `64×64` sobre fundos claro (`#F3F4F6`) e escuro (`#1E1E2E`) sem perda de contorno.
- **Fluidez na Viewport (`ViewportEventBridge`)**: taxa ≥ **30 FPS** em cenas de até 500 faces durante hover + `SnapEngine` + preview Coin3D, sem interferir com órbita/pan/zoom do estilo de navegação ativo.
- **Confiabilidade em Superfícies Curvas**: ≥ **98%** de aprovação no validador *manifold* (`Shape.isValid()`, `Shape.isClosed()`) para operações de `Curved Push/Pull`, `Draw on Surface` e `Shell 3D` em primitivas analíticas (cilindros, cones, esferas, filetes).
- **Precisão Vetorial 2D**: erro dimensional ≤ **`1e-3 mm`** em contornos e furações exportadas para `DXF` e `SVG` em escala `1:1`.
- **Desempenho de Nesting**: cálculo de aproveitamento em chapas para lotes de até **100 peças** em ≤ **2,0 segundos** em modo *headless*.

---

## 2. Personas e Jornadas End-to-End (`v2.1.0`)

### 2.1 Persona 1 — Maker / Impressão 3D ("Lucas")
- **Cenário**: modelagem de um **adaptador cilíndrico / carcaça ergonômica** para sensor e ventilação.
- **Jornada `v2.1.0`**:
  1. Cria um cilindro com `Círculo (C)` + `Push/Pull (P)` e aplica `Casca / Shell (RF-212)` selecionando a face superior com espessura `2.4 mm`.
  2. Ativa **`Desenhar em Superfície` (`RF-211`)** sobre a parede cilíndrica externa e projeta um rasgo retangular e dois furos circulares analíticos.
  3. Usa **`Push/Pull (P)` em face curva (`RF-210`)** no modo radial sobre os furos projetados, abrindo passagens limpas através da parede cilíndrica; na sequência, puxa uma aba externa em `+4 mm` e ajusta para `+3.5 mm` via VCB (`PostAdjust`).
  4. Identifica claramente cada ferramenta pelo novo ícone distinto na toolbar e exporta em `3MF` validado como *manifold* para o OrcaSlicer.

### 2.2 Persona 2 — Marceneira / Projetista de Móveis ("Carla")
- **Cenário**: produção de uma **estante modular em MDF 18 mm** com fundo de 6 mm para corte em router CNC.
- **Jornada `v2.1.0`**:
  1. Modela o móvel usando `ComponentDef` + instâncias `App::Link` (`Lateral_18mm`, `Prateleira_18mm`, `Fundo_6mm`) e atribui materiais/tags.
  2. Aciona **`Lista de Corte / BOM` (`RF-213`)**: o sistema agrupa automaticamente as instâncias idênticas, extrai `C × L × E` via *Oriented Bounding Box (OBB)* e gera a tabela exportável em `CSV`/`Markdown`.
  3. Seleciona os componentes de `18 mm` e aciona **`Nesting 2D em Chapa` (`RF-215`)** configurando chapa `2750 × 1850 mm`, margem `10 mm`, *kerf* de fresa `6 mm` e trava de direção de veio (`0°`).
  4. Exporta o layout multi-chapa diretamente em **`DXF` (`RF-214`)** com camadas separadas (`CUT_OUTER`, `CUT_INNER`, `POCKET`, `LABELS`).

### 2.3 Persona 3 — Projetista Mecânico ("Helena")
- **Cenário**: luva de acoplamento tubular com rasgo de chaveta externo e furos radiais de fixação.
- **Jornada `v2.1.0`**:
  1. Modela a luva tubular, projeta o contorno do furo de parafuso M4 sobre a superfície cilíndrica externa com `Draw on Surface` e perfura radialmente até a parede interna usando `Curved Push/Pull`.
  2. Usa `Curved Push/Pull` direcional (`Shift` travando eixo) para extrudar um ressalto de trava paralelo ao eixo.
  3. Exporta em `STEP` preservando superfícies cilíndricas analíticas exatas.

### 2.4 Persona 4 — Maker Laser / Arquiteto de Maquetes ("Rafael")
- **Cenário**: caixa organizadora e maquete arquitetônica em acrílico/MDF `3 mm` cortada a laser.
- **Jornada `v2.1.0`**:
  1. Modela as chapas encaixadas em 3D usando `Push/Pull` e `Tags` (`Corte`, `Gravacao`).
  2. Executa `Planificar & Exportar 2D` (`RF-214`) gerando um único arquivo `SVG` `1:1` em milímetros com cores semânticas por operação (`#FF0000` corte externo, `#0000FF` corte interno, `#00AA00` gravação), pronto para LightBurn / Inkscape / LaserGRBL.

---

## 3. Escopo, Priorização e Fora de Escopo (`v2.1.0` vs. `v2.2.0+`)

### 3.1 Matriz de Escopo da `v2.1.0`

| Prioridade | Frente | Requisitos | Resumo da Entrega |
| :---: | :--- | :--- | :--- |
| **P0** | **Iconografia Completa `64×64`** | `RF-201`..`RF-203` | 50 ícones dedicados (Marca, 40 comandos de toolbar, 6 proxies de Tree View, 3 painéis), cursores contextuais e teste de conformidade no CI. |
| **P0** | **Viewport Bridge & i18n `.qm`** | `RF-204`..`RF-206` | `ViewportEventBridge` Coin3D conectado ao `ToolManager`, auto-sync do `SpatialIndex`, compilação `.qm` (`pt_BR`/`en_US`) e validação GUI das 4 jornadas v2.0. |
| **P1** | **Superfícies Curvas & Shell 3D** | `RF-210`..`RF-212` | `Push/Pull` em faces cilíndricas/cônicas/esféricas (normal/radial e direcional), `Draw on Surface` (projeção + split em curva) e `Shell / Offset 3D`. |
| **P2** | **Fabricação 2D, BOM & Nesting** | `RF-213`..`RF-215` | `CutList (BOM)` por `ComponentDef`/OBB, planificação XY + exportação `DXF`/`SVG` 1:1 com camadas e `Nesting 2D` em chapas com *kerf* e direção de veio. |

### 3.2 Fora de Escopo na `v2.1.0` (Reservado para `v2.2.0+`)

| Funcionalidade | Versão Alvo | Justificativa |
| :--- | :---: | :--- |
| Planos de Corte (*Section Planes*) interativos e preenchimento de seção | **v2.2** | Foco arquitetônico avançado independente de curvas e fabricação 2D. |
| Cenas e Câmeras salvas associadas a `Tags` | **v2.2** | Apresentação de projetos após estabilização completa da ponte GUI. |
| Texturização UV com imagens *raster* (madeira, tijolo) no Coin3D | **v2.2+** | Exige pipeline de textura UV no `ViewProvider` fora do núcleo B-Rep. |
| Sandbox / modelagem de terrenos orgânicos (*From Contours* / *Smoove*) | **v2.3+** | Escopo especializado de paisagismo/malha poligonal. |

---

## 4. Reformulação Completa da Iconografia e Identidade Visual (`SketchPrint Icon System v2.1`)

### 4.1 Diagnóstico dos Ícones Atuais (`v1.0` / `v2.0`)

Os 4 arquivos existentes em `Resources/icons/` (`SketchPrint.svg`, `QuickDraw.svg`, `PushPull.svg`, `PrintExport.svg`) apresentam quatro problemas críticos:
1. **Sobrecarga de reuso**: 35 comandos distintos exibem apenas 4 ícones (ex.: `Mover`, `Rotacionar`, `Escalar`, `Borracha`, `Fillet`, `Chamfer`, `Booleanas`, `Trena`, `Transferidor`, `Cotas 3D` e `Balde de Tinta` mostram todos o mesmo cubo `SketchPrint.svg`).
2. **Baixo contraste em tema claro**: todos usam `stroke="#FFFFFF"`, tornando bordas e detalhes invisíveis sobre fundos claros do Qt/FreeCAD.
3. **Grade pequena (`24×24`)**: falta `viewBox="0 0 64 64"` padronizado pelo FreeCAD para renderização nítida em toolbars `16px`/`24px`/`32px` e telas Retina/HiDPI.
4. **Árvore de objetos indiferenciada**: `Solid`, `Group`, `ComponentDef`, `ComponentInstance`, `GuideLine` e `Dimension3D` compartilham o mesmo ícone na *Tree View*.

### 4.2 Design System Visual (`SketchPrint Icon System v2.1`)

#### Regras Geométricas & Canvas
- **Canvas padrão**: `viewBox="0 0 64 64"` (sem atributos fixos conflitantes ou com `width="64" height="64"`), área de conteúdo principal dentro de `56×56` (margem de segurança `4 px` em cada lado para evitar corte anti-aliasing).
- **Perspectiva unificada**:
  - **Ferramentas 3D / Sólidos / Modificadores**: projeção isométrica/axonométrica consistente (`~30°`), faces iluminadas de cima-esquerda para baixo-direita.
  - **Ferramentas 2D / Desenho / Fabricação 2D**: projeção ortogonal limpa com vértices e marcadores de *snap* bem definidos (aludindo ao motor de inferência do SketchPrint).
- **Espessura e legibilidade em `16×16` e `24×24`**:
  - Contornos externos estruturais: `stroke-width="2.5"` a `3.5"` (equivalente a ~1 px nítido em `20×20`), `stroke-linecap="round"`, `stroke-linejoin="round"`.
  - Máximo de **3 elementos visuais primários** por ícone (forma base + ação/seta + detalhe identificador) para reconhecimento instantâneo sem ruído.
- **Compatibilidade Dual-Theme (Light + Dark)**:
  - **Proibido** usar `#FFFFFF` puro como traço externo de contorno ou linha isolada sem halo.
  - **Contorno estrutural universal**: `#0F172A` (*Slate 900*) em formas preenchidas; para ícones lineares (ex.: `Linha`, `Cotas`), utilizar traço colorido saturado com sub-camada ou preenchimento sólido de alto contraste legível tanto em `#F3F4F6` quanto em `#1E1E2E`.
  - **Volume e profundidade**: faces 3D usam **3 tons da família** (Topo claro, Esquerda médio, Direita sombra) + brilho sutil opcional (`#FFFFFF` com `opacity="0.35"` nas arestas internas iluminadas).
- **Higiene Técnica de SVG**: apenas SVG estático puro (`<path>`, `<polygon>`, `<rect>`, `<circle>`, `<line>`, `<defs>/<linearGradient>` simples), sem `<script>`, fontes externas, bitmaps embutidos (`data:image`) ou IDs duplicados; tamanho alvo **≤ 12 KB** por arquivo.

#### Paleta Semântica por Família Funcional

| Família / Toolbar | Cor Primária | Claro (Topo/Destaque) | Sombra | Acento de Ação | Significado Visual |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Marca SketchPrint** | `#0284C7` | `#38BDF8` | `#0369A1` | `#10B981` | Modelagem Direta + Impressão 3D |
| **1. Seleção & Organização** | `#3B82F6` | `#93C5FD` | `#1D4ED8` | `#F59E0B` / `#FB7185` | Seleção azul, containers âmbar, Borracha rosa-coral |
| **2. Desenho 2D & Superfície** | `#10B981` | `#6EE7B7` | `#047857` | `#0284C7` | Esboço direto esmeralda + pontos de snap verdes/azul |
| **3. Edição 3D & Curvas** | `#0EA5E9` | `#7DD3FC` | `#0369A1` | `#F97316` / `#10B981` | Sólidos azul-ciano + setas/operações laranja ou esmeralda |
| **4. Construção & Acabamento** | `#EAB308` | `#FDE047` | `#A16207` | `#8B5CF6` | Instrumentos de medição amarelos + pintura violeta/multicolor |
| **5. Fabricação 3D/2D & Ponte** | `#06B6D4` | `#67E8F9` | `#0E7490` | `#22C55E` / `#F97316` | Bico/chapa ciano + validação verde / laser-CNC laranja |
| **Tree View Proxies** | Neutros + família | `#CBD5E1` | `#475569` | Cor do tipo | Leitura discreta em `16×16` na árvore do documento |

#### Convenção de Nomenclatura e Retrocompatibilidade
- Todos os novos ícones residem em `Resources/icons/` com prefixo explícito `SP_<Nome>.svg` (ex.: `SP_PushPull.svg`, `SP_Line.svg`).
- O ícone oficial da marca e manifesto continua sendo `Resources/icons/SketchPrint.svg` (reprojetado em `64×64` Dual-Theme).
- Os três ícones legados (`QuickDraw.svg`, `PushPull.svg`, `PrintExport.svg`) são **atualizados** para o padrão `64×64` Dual-Theme mantendo seus nomes de arquivo para preservar compatibilidade com macros externas, scripts de usuário e aliases `v1.0`, enquanto os comandos `v2.1` passam a referenciar seus respectivos `SP_*.svg`.

### 4.3 Catálogo Completo de Reformulação dos Ícones (50 Ícones Dedicados)

#### A. Identidade do Workbench (1 Ícone)

| Alvo / Registro | Arquivo SVG | Metáfora Visual & Diretriz de Design (`64×64`) |
| :--- | :--- | :--- |
| `SketchPrintWorkbench` (`package.xml`, `init_gui.py`) | `SketchPrint.svg` | Cubo isométrico SketchPrint (azul `#38BDF8`/`#0284C7`) com face superior sendo erguida em degrau por seta vertical esmeralda (`#10B981`) e contorno `#0F172A`, sintetizando *Sketch + Push/Pull + Impressão 3D*. |

#### B. Toolbar 1 — `SketchPrint - Selecao` (6 Comandos → 6 Ícones)

| Comando FreeCAD | Arquivo SVG | Metáfora Visual & Diretriz de Design (`64×64`) |
| :--- | :--- | :--- |
| `SketchPrint_Select` | `SP_Select.svg` | Seta clássica de ponteiro em `#0F172A` com preenchimento branco-gelo `#F8FAFC` e pequeno contorno pontilhado azul `#3B82F6` indicando seleção de face/caixa. |
| `SketchPrint_MakeGroup` | `SP_MakeGroup.svg` | Dois blocos azuis sobrepostos cercados por caixa delimitadora tracejada âmbar `#F59E0B` com cantos reforçados. |
| `SketchPrint_MakeComponent` | `SP_MakeComponent.svg` | Bloco azul-ciano ligado por ícone de elo/instância `#10B981` a um segundo bloco fantasma sincronizado dentro de bounding box sólida `#0284C7`. |
| `SketchPrint_MakeUnique` | `SP_MakeUnique.svg` | Dois blocos de componente com o elo de vínculo rompido no centro (`⚡`/corte em `#F97316`), destacando o bloco da frente como único. |
| `SketchPrint_Explode` | `SP_Explode.svg` | Caixa pontilhada abrindo-se em 4 setas divergentes `#F97316` com faces/arestas se soltando para o contexto pai. |
| `SketchPrint_Eraser` | `SP_Eraser.svg` | Borracha escolar inclinada em rosa-coral `#FB7185` / creme `#FDE68A` com contorno `#0F172A` apagando uma aresta pontilhada sobre duas faces coplanares em fusão. |

#### C. Toolbar 2 — `SketchPrint - Desenho` (8 Comandos `v2.0` + 1 Novo `v2.1` → 9 Ícones)

| Comando FreeCAD | Arquivo SVG | Metáfora Visual & Diretriz de Design (`64×64`) |
| :--- | :--- | :--- |
| `SketchPrint_Line` | `SP_Line.svg` | Lápis técnico esmeralda `#10B981` traçando segmento diagonal nítido `#0F172A` entre dois pontos de snap `Endpoint` verdes (`#22C55E`) destacados. |
| `SketchPrint_Rectangle` | `SP_Rectangle.svg` | Retângulo ortogonal preenchido em azul-esmeralda translúcido (`#6EE7B7` / `#047857`) com diagonal sutil e dois cantos de *snap* destacados. |
| `SketchPrint_RotatedRectangle` | `SP_RotatedRectangle.svg` | Retângulo inclinado a `~30°` com transferidor circular parcial na base e seta curva de ângulo em `#F97316`. |
| `SketchPrint_Circle` | `SP_Circle.svg` | Círculo analítico contínuo preenchido (`#6EE7B7`), borda `#047857`/`#0F172A`, ponto central `#558B2F` e linha de raio indicando medida. |
| `SketchPrint_Arc` | `SP_Arc2Pt.svg` | Arco circular limpo com 2 pontos de extremidade destacados em verde `#22C55E` e seta de flecha/abaulamento (*bulge*) ciano `#0EA5E9` no ápice. |
| `SketchPrint_Arc3Pt` | `SP_Arc3Pt.svg` | Arco circular com **3 pontos de controle** explícitos (início, meio da curva, fim) em verde/ciano e traço auxiliar do raio. |
| `SketchPrint_Polygon` | `SP_Polygon.svg` | Hexágono regular nítido (6 lados) em `#6EE7B7` / `#047857` com vértices facetados evidentes e raio até o vértice/apótema. |
| `SketchPrint_Offset` | `SP_Offset.svg` | Dois contornos concêntricos em L/retângulo (externo `#0F172A`, interno `#10B981`) com dupla seta indicando deslocamento paralelo uniforme. |
| `SketchPrint_DrawOnSurface` *(Novo v2.1)* | `SP_DrawOnSurface.svg` | Lápis `#10B981` projetando contorno fechado curvo diretamente sobre uma casca cilíndrica azul-ciano `#38BDF8` com raios de projeção pontilhados. |

#### D. Toolbar 3 — `SketchPrint - Edicao 3D` (11 Comandos `v2.0` + 1 Novo `v2.1` → 12 Ícones)

| Comando FreeCAD | Arquivo SVG | Metáfora Visual & Diretriz de Design (`64×64`) |
| :--- | :--- | :--- |
| `SketchPrint_PushPull` | `SP_PushPull.svg` | Bloco isométrico `#38BDF8`/`#0284C7` com face superior destacada sendo extrudada por seta 3D sólida laranja-vibrante `#F97316` (ou esmeralda `#10B981` com contorno `#0F172A`) apontando para cima. |
| `SketchPrint_Move` | `SP_Move.svg` | Cruz ortogonal de 4 setas direcionais `#F97316` com pequeno cubo translúcido deslocado do original pontilhado. |
| `SketchPrint_Rotate` | `SP_Rotate.svg` | Transferidor circular 3D `#0EA5E9` com duas setas curvas opostas `#F97316` ao redor de eixo central vertical. |
| `SketchPrint_Scale` | `SP_Scale.svg` | Cubo pequeno no canto inferior esquerdo crescendo em cubo maior externo via caixa amarela `#EAB308` com alças quadradas e seta diagonal. |
| `SketchPrint_FollowMe` | `SP_FollowMe.svg` | Perfil em L varrendo continuamente um caminho de canto `90°` em curva tubular/moldura `#0EA5E9` com seta de direção `#F97316`. |
| `SketchPrint_Fillet` | `SP_Fillet.svg` | Canto de bloco isométrico com aresta arredondada suavemente em arco destacado laranja `#F97316` (em contraste ao contorno `#0F172A`). |
| `SketchPrint_Chamfer` | `SP_Chamfer.svg` | Canto de bloco isométrico com chanfro plano biselado `45°` destacado em `#F97316` e face chanfrada visível. |
| `SketchPrint_ShellOffset` *(Novo v2.1)* | `SP_ShellOffset.svg` | Cubo/cilindro aberto no topo revelando cavidade interna oca com parede de espessura uniforme destacada em ciano `#38BDF8` e seta de espessura `#F97316`. |
| `SketchPrint_BooleanUnion` | `SP_BooleanUnion.svg` | Cubo + esfera/cubo fundidos com contorno externo único contínuo `#0F172A` e preenchimento sólido unificado `#0EA5E9` (sinal `+` sutil). |
| `SketchPrint_BooleanSubtract` | `SP_BooleanSubtract.svg` | Cubo sólido `#0EA5E9` com rebaixo côncavo subtraído e bloco ferramenta pontilhado em contorno tracejado `#EF4444`. |
| `SketchPrint_BooleanIntersect` | `SP_BooleanIntersect.svg` | Dois volumes em contorno tracejado `#64748B` com apenas a lente/volume de interseção central preenchido em `#10B981` sólido. |
| `SketchPrint_BooleanTrim` | `SP_BooleanTrim.svg` | Dois volumes encaixados com face de corte destacada por linha vermelha/laranja `#F97316`, preservando o sólido ferramenta intacto. |

#### E. Toolbar 4 — `SketchPrint - Construcao` (4 Comandos → 4 Ícones)

| Comando FreeCAD | Arquivo SVG | Metáfora Visual & Diretriz de Design (`64×64`) |
| :--- | :--- | :--- |
| `SketchPrint_TapeMeasure` | `SP_TapeMeasure.svg` | Corpo de trena amarela `#EAB308` com fita metálica estendida `#FDE047` e marcações pretas `#0F172A` + linha-guia tracejada. |
| `SketchPrint_Protractor` | `SP_Protractor.svg` | Semicírculo graduado amarelo `#EAB308` com base plana e braço angular de `45°` em `#0F172A` + marcações de grau. |
| `SketchPrint_Dimension3D` | `SP_Dimension3D.svg` | Linha de cota paralela entre duas linhas de chamada `#0F172A` com setas nas pontas e placa central estilizada `"12"` em `#0EA5E9`. |
| `SketchPrint_PaintBucket` | `SP_PaintBucket.svg` | Balde de tinta inclinado `#CBD5E1`/`#475569` derramando gota vibrante violeta/ciano (`#8B5CF6` → `#06B6D4`) sobre face plana. |

#### F. Toolbar 5 — `SketchPrint - Fabricacao` (6 Comandos `v2.0` + 3 Novos `v2.1` → 9 Ícones)

| Comando FreeCAD | Arquivo SVG | Metáfora Visual & Diretriz de Design (`64×64`) |
| :--- | :--- | :--- |
| `SketchPrint_ExportToSlicer` (+ alias `SketchPrint_PrintExport`) | `SP_ExportSlicer.svg` | Bico de extrusora 3D metálico `#475569` / `#06B6D4` depositando camada sobre mesa de impressão com seta rápida verde `#22C55E`. |
| `SketchPrint_ExportFile` | `SP_ExportFile.svg` | Bloco isométrico saindo em seta ascendente para dentro de badge documental com abas `3MF / STEP` em ciano `#06B6D4`. |
| `SketchPrint_ValidateManifold` | `SP_ValidateManifold.svg` | Sólido cubo fechado em `#38BDF8` com escudo/checkmark esmeralda `#22C55E` no canto inferior direito (estanqueidade verificada). |
| `SketchPrint_CutListBOM` *(Novo v2.1)* | `SP_CutListBOM.svg` | Prancheta/tabela compacta `#F8FAFC` com linhas de lista e badge de peça retangular cotada em `#0EA5E9` / `#EAB308`. |
| `SketchPrint_Export2D` *(Novo v2.1)* | `SP_Export2D.svg` | Peça 3D rebatida por seta curva para plano XY 2D com contorno vetorial de corte laranja `#F97316` e tag `DXF`. |
| `SketchPrint_Nesting2D` *(Novo v2.1)* | `SP_Nesting2D.svg` | Chapa retangular ciano claro `#E0F2FE` contendo 4 peças geométricas encaixadas otimizadamente (`#0284C7` e `#10B981`) com folga visível. |
| `SketchPrint_QuickSketch` | `SP_QuickSketch.svg` | Plano com grade ortogonal e contorno vermelho paramétrico com restrição perpendicular estilo FreeCAD Sketcher + elo SketchPrint. |
| `SketchPrint_ImprintQuickSketch` | `SP_ImprintQuickSketch.svg` | Sketch vermelho/verde sendo estampado (*imprint*) diretamente sobre face de sólido azul `#38BDF8` por seta descendente. |
| `SketchPrint_Preferences` | `SP_Preferences.svg` | Engrenagem limpa de 8 dentes em ardósia `#475569` com anel interno azul `#38BDF8` e contorno `#0F172A`. |

#### G. Ícones da Tree View & Painéis/Docks (9 Ícones)

| Entidade / Painel | Arquivo SVG | Metáfora Visual (`16×16` legível em `64×64`) |
| :--- | :--- | :--- |
| `SketchPrint::Solid` (`solid_proxy.py`) | `SP_Tree_Solid.svg` | Cubo sólido azul-ciano limpo `#38BDF8`/`#0284C7` com contorno `#0F172A`. |
| `SketchPrint::Group` (`group_proxy.py`) | `SP_Tree_Group.svg` | Pasta/contêiner translúcido com borda tracejada âmbar `#F59E0B` envolvendo dois mini-blocos. |
| `SketchPrint::ComponentDef` (`component_proxy.py`) | `SP_Tree_ComponentDef.svg` | Bloco mestre sólido `#0EA5E9` com losango/símbolo de matriz `#10B981`. |
| `SketchPrint::ComponentInstance` (`App::Link`) | `SP_Tree_ComponentInstance.svg` | Bloco com seta curva de link `#10B981` no canto inferior esquerdo. |
| `GuideLine` / `GuidePoint` (`guide_proxy.py`) | `SP_Tree_Guide.svg` | Linha diagonal tracejada grafite `#334155` com marcador `×` amarelo `#EAB308`. |
| `Dimension3D` (`guide_proxy.py`) | `SP_Tree_Dimension3D.svg` | Cota compacta horizontal com duas setas opostas e barras verticais de chamada. |
| Dock `Entity Info` | `SP_Panel_EntityInfo.svg` | Círculo azul `#0284C7` com letra `i` estilizada + micro-bloco de geometria. |
| Dock `Tags` | `SP_Panel_Tags.svg` | Etiqueta inclinada `#F59E0B` com furo e pequeno olho de visibilidade. |
| Dock `Materiais` | `SP_Panel_Materials.svg` | Grade 2×2 de amostras coloridas (madeira, PLA ciano, metal, vidro). |

---

## 5. Especificação Funcional Detalhada (`RF-201` a `RF-215`)

### 5.1 Iconografia, Cursores e Ponte GUI (`RF-201` a `RF-206`)

#### `RF-201` — Biblioteca Completa de Ícones SVG `64×64` e Mapeamento 1-para-1
- **Objetivo**: substituir todos os ícones reutilizados por ícones dedicados do *SketchPrint Icon System v2.1*.
- **Comportamento**:
  - Cada comando registrado em `freecad/sketchprint/init_gui.py` (40 comandos nas 5 toolbars + alias `SketchPrint_PrintExport`) aponta exclusivamente para seu `SP_*.svg` dedicado via `get_icon_path(...)`.
  - Os *ViewProviders* de `Solid`, `Group`, `ComponentDef`, `ComponentInstance`, `GuideLine`/`GuidePoint` e `Dimension3D` retornam seus respectivos `SP_Tree_*.svg`.
  - Os três arquivos legados (`QuickDraw.svg`, `PushPull.svg`, `PrintExport.svg`) são atualizados para `64×64` Dual-Theme mantendo compatibilidade caso referenciados por scripts antigos.
- **Critérios de Aceite**:
  - Nenhum comando distinto nas 5 toolbars compartilha o mesmo caminho de ícone (exceto o alias `SketchPrint_PrintExport` -> `SketchPrint_ExportToSlicer`).
  - Inspeção visual em tema Claro e tema Escuro do FreeCAD confirma contraste nítido em `16×16`, `24×24`, `32×32` e `64×64`.

#### `RF-202` — Cursores Contextuais na Viewport 3D e Badges de Modificador
- **Objetivo**: exibir na viewport um `QCursor` personalizado derivado do ícone da ferramenta ativa com *hotspot* exato na ponta de ação e *badges* dinâmicos de estado (`+` para Cópia/`Ctrl`, ícone de cadeado para trava `Shift`/setas, conta-gotas para `Alt` no Balde de Tinta).
- **Critérios de Aceite**:
  - Trocar de ferramenta atualiza imediatamente o cursor apenas sobre a viewport 3D (restaurando o cursor padrão na Tree View e painéis).
  - Pressionar `Ctrl`/`Shift`/`Alt` atualiza o *badge* do cursor em < 16 ms.

#### `RF-203` — Auditoria Automatizada de Ícones no CI
- **Objetivo**: impedir regressões visuais ou retorno de ícones duplicados.
- **Comportamento**: novo teste `tests/test_icons_compliance.py` valida que todo arquivo `.svg` em `Resources/icons/` é XML bem-formado, possui `viewBox="0 0 64 64"`, pesa `<= 12 KB`, não contém `<script>` nem URLs externas, não usa `#FFFFFF` como cor principal de traço estrutural externo sem preenchimento, e verifica unicidade do mapeamento `Pixmap` entre comandos.

#### `RF-204` — Ponte de Eventos Coin3D (`ViewportEventBridge`)
- **Objetivo**: conectar os eventos reais do mouse na viewport 3D do FreeCAD (`SoLocation2Event`, `SoMouseButtonEvent` e duplo-clique) ao `ToolManager` / `InteractiveTool` e ao `CoinRaycaster`.
- **Fluxo**:
  - Ao ativar o workbench e enquanto houver ferramenta SketchPrint ativa (exceto quando a navegação de câmera estiver interceptando arraste do botão do meio ou modo de câmera nativo), `ViewportEventBridge` captura `mouse move`, `left press/release` e `double click`, constrói `CameraRay` via `CoinRaycaster.build_ray_from_view()` e despacha para `tool.on_mouse_move(...)` / `tool.on_mouse_press(...)`.
  - Ao desativar o workbench ou fechar a vista ativa, remove os callbacks Coin3D com segurança (`removeEventCallbackPivy`) sem deixar referências pendentes.
- **Critérios de Aceite**:
  - Desenhar com `Linha (L)`, `Retângulo (R)`, `Círculo (C)` e extrudar com `Push/Pull (P)` funciona end-to-end apenas com cliques e movimentos reais do mouse na viewport 3D.
  - Navegação de câmera (padrão FreeCAD ou *SketchUp Navigation*) nunca é bloqueada pelo bridge.

#### `RF-205` — Sincronização Automática do `SpatialIndex` com `ContextStack` & Destaque ao Vivo
- **Objetivo**: manter o `SpatialIndex` do `SnapEngine` sempre atualizado com os vértices, arestas, centros e guias do documento ativo e do contexto atual (`ContextStack`).
- **Comportamento**:
  - Reconstrói o índice espacial ao abrir documento, trocar contexto (`Edit Context` / `Exit Context`) ou após `commitTransaction()` / `Undo` / `Redo`.
  - Exibe destaque leve via `OverlayManager` na face ou aresta sob o cursor antes do primeiro clique em ferramentas dependentes de alvo (`Push/Pull`, `Offset`, `Borracha`, `Fillet`, `Balde de Tinta`).
- **Critérios de Aceite**:
  - Após criar um retângulo ou extrudar uma face, o próximo movimento do cursor imediatamente oferece `Endpoint` e `Midpoint` nas novas arestas sem ação manual de refresh.

#### `RF-206` — Internacionalização Completa (`.ts` → `.qm`)
- **Objetivo**: compilar os catálogos `pt_BR` e `en_US` (`Resources/translations/*.qm`), cobrindo 100% das strings das toolbars, menus, tooltips, dicas da Status Bar, rótulos da VCB e novos diálogos da v2.1 (`CutList`, `Export 2D`, `Nesting 2D`, `Shell`).
- **Critérios de Aceite**: alternar idioma nas preferências do SketchPrint/FreeCAD reflete em todos os novos textos sem strings órfãs sem tradução.

---

### 5.2 Modelagem Direta em Superfícies Curvas & Shell (`RF-210` a `RF-212`)

#### `RF-210` — `Push/Pull` em Superfícies Curvas (Normal/Radial e Direcional)
- **Objetivo**: remover a restrição da v2.0 em faces não-planas (`NonPlanarFaceError`) permitindo empurrar/puxar faces **cilíndricas, cônicas, esféricas, toroidais e superfícies extrudadas** com topologia B-Rep estanque.
- **Modos de Operação**:
  1. **Modo Normal / Radial (padrão)**: desloca cada ponto da face ao longo de sua normal local (aumento/redução de raio em cilindros/esferas, ressaltos ou rebaixos radiais em sub-faces impressas sobre tubos).
  2. **Modo Direcional / Vetor (`Shift` ou tecla de seta `→`/`←`/`↑`)**: extruda a face curva em translação rígida ao longo de um eixo travado (ex.: puxar uma bossa circular perpendicular ao eixo de um cilindro).
- **Regras B-Rep Críticas**:
  - Para **sub-face impressa em face cilíndrica/cônica** (ex.: retângulo ou círculo projetado em tubo):
    - `d > 0` (externo): constrói sólido de espessamento entre a superfície original e a superfície *offsetada* (`r + d`), unindo ao sólido hospedeiro (`Fuse` + `removeSplitter()` controlado).
    - `d < 0` (interno): constrói sólido de corte entre a superfície original e `r - |d|`; quando `|d|` alcança a parede interna oposta de um tubo oco (dentro da tolerância + *oversize* de `0.05 mm`), abre **furo radial passante limpo** sem película residual.
  - **Guarda de Raio Mínimo / Degeneração**: se uma retração radial negativa ultrapassar o eixo central de um cilindro/cone (`r + d <= VERTEX_TOL`), bloqueia com erro amigável ou realiza *clamp* informativo sem corromper o sólido (`abortTransaction()`).
  - Suporta **`Ctrl`** (nova face/degrau na fronteira), **duplo clique** (repetir último deslocamento) e **`PostAdjust`** na VCB.
- **Critérios de Aceite**:
  - Aumentar ou reduzir o diâmetro de um cilindro por `Push/Pull` radial preserva superfície analítica exata no `STEP`.
  - Empurrar uma sub-face circular impressa na parede externa de um tubo oco até a parede interna abre furo radial passante com `Shape.isValid() == True` e `Shape.isClosed() == True`.

#### `RF-211` — Desenho Projetado em Superfícies Curvas (`Draw on Surface`)
- **Objetivo**: permitir desenhar contornos fechados diretamente sobre superfícies curvas e imprimi-los (*face splitting*) na superfície hospedeira para posterior `Curved Push/Pull` ou `Balde de Tinta`.
- **Fluxo de Interação**:
  - Usuário ativa **`Draw on Surface`** e seleciona o sub-modo na VCB/toolbar (`Linha`, `Retângulo`, `Círculo`, `Arco`, `Offset`).
  - Hover sobre face curva calcula plano tangente local no ponto de *hit* do raio e orienta os guias/previews acompanhando a curvatura da superfície.
  - Ao confirmar as dimensões (ex.: raio `5 mm` ou retângulo `20×10 mm`), o contorno é projetado sobre a face alvo (projeção normal/paralela via OpenCASCADE `makeParallelProjection` / projeção geodésica em cilindro) e aplicado via `imprinting` na superfície curva.
- **Critérios de Aceite**:
  - Desenhar um círculo de raio `6 mm` sobre um cilindro `Ø40 mm` divide a face cilíndrica em duas regiões válidas e selecionáveis independentemente, mantendo o sólido fechado estanque.

#### `RF-212` — Casca / Parede Fina 3D (`Shell / Offset 3D`)
- **Objetivo**: converter qualquer sólido fechado em uma casca oca de parede uniforme (essencial para cases eletrônicos, dutos, vasos e invólucros para impressão 3D) em 1 operação direta.
- **Fluxo de Interação**:
  - Selecionar **1 ou mais faces** (planas ou curvas) que permanecerão abertas → ativar `Shell` → arrastar ou digitar espessura na VCB (`+` externa, `-` interna, padrão interna `-2.0 mm`) → confirmar + `PostAdjust`.
- **Comportamento B-Rep**: utiliza `Shape.makeThickness(faces_to_remove, offset, tolerance, ...)` com modo *Intersection* para cantos limpos e fallback seguro quando a espessura exceder raios locais.
- **Critérios de Aceite**:
  - Selecionar a face superior de um bloco chanfrado ou cilindro e aplicar `-2.4 mm` gera recipiente oco estanque aprovado no validador *manifold* em 1 passo de `Undo`.

---

### 5.3 Pipeline de Fabricação 2D, BOM e Nesting (`RF-213` a `RF-215`)

#### `RF-213` — Lista de Corte / BOM Automática (`CutList`)
- **Objetivo**: extrair automaticamente uma lista estruturada de peças/chapas a partir de `SketchPrint::Group`, `ComponentDef`/`App::Link` e `SketchPrint::Solid` do documento (respeitando filtro de `Tags` visíveis ou seleção ativa).
- **Algoritmo de Medição (*Headless*)**:
  - Calcula a **Oriented Bounding Box (OBB)** mínima de cada sólido válido para obter dimensões independentes de sua rotação no espaço 3D: `Comprimento >= Largura >= Espessura` (em unidades do documento ou `mm`).
  - Agrupa peças idênticas por `ComponentDef` (ou assinatura geométrica/dimensões), contabilizando **Quantidade (`Qtd`)**, **Nome**, **Tag**, **Material**, **Área da Face Principal**, **Volume** e **Indicação de Plano/3D** (se é chapa prismática planificável ou peça 3D complexa).
- **Saídas**:
  - Diálogo tabular interativo (`CutListDialog`) com ordenação, seleção de peças para planificar/aninhar e exportação direta em **`.csv`**, **`.md`** (Markdown) e **`.json`**.
- **Critérios de Aceite**:
  - Uma estante com 4 instâncias `App::Link` de `Prateleira_18mm` rotacionadas ou transladadas reporta exatamente `1 linha | Qtd: 4 | 800 × 400 × 18 mm`.

#### `RF-214` — Planificação Automática XY & Exportação Vetorial 2D (`DXF` / `SVG`)
- **Objetivo**: rebater faces/chapas prismáticas selecionadas para o plano XY `Z=0` e exportar contornos limpos em escala **`1:1` (mm)** para corte a laser, plotagem e router CNC.
- **Regras Geométricas & Camadas**:
  - Identifica automaticamente a maior face plana de apoio da chapa (*base face*), transforma o sólido para o plano XY e extrai:
    - **`CUT_OUTER`**: contorno externo fechado (`OuterWire`).
    - **`CUT_INNER`**: furos passantes internos (`InnerWires`).
    - **`POCKET`**: rebaixos não-passantes (faces paralelas intermediárias detectadas por altura `Z` distinta).
    - **`ENGRAVE`** / **`LABELS`**: marcações de texto/ID da peça (opcional).
  - **Preservação Analítica**: arcos e círculos reais do B-Rep são exportados como entidades `ARC`/`CIRCLE` nativas no **DXF (R12 / AC1009 ou R2000)** e `<path>` / `<circle>` precisos no **SVG** (unidades explícitas em `mm`), evitando serrilhado poligonal sempre que a curva for analítica.
  - **Compensação de Kerf (Opcional)**: permite aplicar offset `± kerf/2` na geometria exportada para compensação direta de feixe laser/fresa.
- **Critérios de Aceite**:
  - Um retângulo `100 × 50 mm` com furo circular `Ø10 mm` inclinado a `45°` no espaço 3D é planificado no plano XY e exportado para `DXF` e `SVG` com dimensões exatas dentro de `1e-3 mm` e 2 camadas distintas (`CUT_OUTER` e `CUT_INNER`).

#### `RF-215` — Nesting 2D em Chapas (`Sheet Nesting`)
- **Objetivo**: distribuir automaticamente peças planificadas sobre uma ou mais chapas padrão de matéria-prima, minimizando desperdício de MDF, compensado, acrílico ou chapa metálica.
- **Parâmetros Configuráveis**:
  - **Dimensões da Chapa**: presets (`MDF 2750×1850 mm`, `Compensado 2440×1220 mm`, `Laser 600×400 mm`, `Laser 1200×900 mm`) + largura/altura customizadas.
  - **Margem de borda** (`mm`), **Espaçamento entre peças / Kerf** (`mm`).
  - **Rotações permitidas**: Livre (`0°/90°/180°/270°`), Trava de Veio (`0°/180°` apenas) ou Fixa (`0°`).
- **Estratégia Algorítmica (*Headless* em Python puro + `Part` B-Rep)**:
  - Fase 1: ordenação heurística (*Best-Fit Decreasing* por área/perímetro) com encaixe *Bottom-Left Skyline / Guillotine* usando *bounding boxes* e checagem de colisão poligonal real (suportando encaixe de peças dentro de recortes internos quando aplicável).
  - Multi-chapa automático (`Chapa_01`, `Chapa_02`, ...) com cálculo de **% de Aproveitamento**, **Área Útil** e **Área de Sobra**.
- **Saídas**:
  - Preview visual 2D no diálogo `NestingDialog`, geração opcional de um Grupo 2D `NestingPreview` no documento FreeCAD e exportação direta para **`DXF`** ou **`SVG`** (1 arquivo por chapa ou arquivo único com chapas lado a lado).
- **Critérios de Aceite**:
  - Em lote de 20 peças retangulares e em L, gera layout sem nenhuma sobreposição entre peças ou violação de margem/*kerf* e exporta todas as chapas para `DXF`/`SVG` válidos.

---

## 6. Arquitetura Técnica & Evolução Modular (`v2.1.0`)

### 6.1 Arquitetura em Camadas Atualizada

Mantêm-se integralmente todos os 8 invariantes arquiteturais de [`AGENTS.md`](../AGENTS.md), em especial a separação estrita *headless* (`sketchprint/geometry/`, `sketchprint/export/`, `sketchprint/core/vcb_parser.py` livres de imports de `FreeCADGui`, `PySide6` ou `pivy`):

```mermaid
flowchart TD
    UI["Camada UI / PySide6 (Toolbars 64x64, Docks, VCB, CutListDialog, NestingDialog)"] --> CTRL["WorkbenchController (Cursores, ShortcutFilter, Docks, Navigation)"]
    CTRL --> BRIDGE["ViewportEventBridge (Coin3D Pivy Mouse/DoubleClick -> ToolManager)"]
    BRIDGE --> SM["ToolManager & InteractiveTool (State Machine + PostAdjust)"]
    SM --> INF["SnapEngine + SpatialIndex (Auto-sync ContextStack)"]
    SM --> VIEW["OverlayManager (SoSeparator UNPICKABLE, Previews Curvos, Highlights)"]
    SM --> TX["TransactionManager (Atomic Undo/Redo)"]
    TX --> BREP["sketchprint/geometry/ (Headless OCCT: Push/Pull Plano+Curvo, DrawOnSurface, Shell)"]
    BREP --> OBJ["sketchprint/objects/ (Solid, Group, ComponentDef/App::Link, Tags, Guias)"]
    OBJ --> EXP["sketchprint/export/ (3MF/STL/STEP + Manifold + BOM + Flatten XY + Nesting + DXF/SVG)"]
```

### 6.2 Fluxos Principais da `v2.1.0`

#### A. Fluxo `Draw on Surface` + `Push/Pull Curvo`

```mermaid
sequenceDiagram
    participant U as Usuário (Viewport 3D)
    participant B as ViewportEventBridge
    participant T as SurfaceTool / PushPullTool
    participant G as curved_ops.py (OCCT Headless)
    participant D as SketchPrint::Solid

    U->>B: Move/Click sobre face cilíndrica
    B->>T: CameraRay + SnapResult na superfície curva
    T->>G: project_contour_on_surface(shape, face_idx, contour_edges)
    G-->>T: Arestas projetadas + face splitting válido
    T->>D: Atualiza Shape dentro de openTransaction()
    U->>T: Ativa Push/Pull (P) e arrasta distância d (ou VCB)
    T->>G: execute_curved_push_pull(shape, sub_face_idx, d, mode="radial|vector")
    alt d < 0 atinge parede interna oposta
        G->>G: Constrói sólido de corte radial oversized + Cut + removeSplitter()
    else d > 0 (ressalto / extensão)
        G->>G: Constrói sólido offsetado entre S(0) e S(d) + Fuse + removeSplitter()
    end
    G-->>T: Shape fechado válido + propagação FaceMaterials
    T->>D: Commit + entra em estado PostAdjust
```

#### B. Pipeline `BOM → Planificação XY → Nesting 2D → DXF/SVG`

```mermaid
flowchart LR
    DOC["Objetos Selecionados / Tags Visíveis"] --> BOM["bom_cutlist.py (OBB + Agrupamento ComponentDef)"]
    BOM -->|CSV / MD / JSON| TAB["CutListDialog"]
    BOM --> FLAT["export_2d.py (Detecção Base Face + Projeção XY)"]
    FLAT -->|Sem Nesting| VEC1["DXF R12/R2000 ou SVG 1:1 (Camadas CUT/POCKET)"]
    FLAT -->|Com Nesting| NEST["nesting_2d.py (Chapa, Kerf, Veio 0°/90°)"]
    NEST --> VEC2["DXF / SVG Multi-Chapa + % Aproveitamento"]
```

### 6.3 Mapa de Arquivos Novos e Impactados

#### Novos Módulos e Assets Previstos
- `Resources/icons/SP_*.svg`: 49 novos arquivos SVG `64×64` + atualização de `SketchPrint.svg`, `QuickDraw.svg`, `PushPull.svg` e `PrintExport.svg` para `64×64`.
- `Resources/translations/*.qm`: binários compilados `SketchPrint_pt_BR.qm` e `SketchPrint_en_US.qm`.
- `sketchprint/viewport/event_bridge.py`: `ViewportEventBridge` (Coin3D `SoLocation2Event`/`SoMouseButtonEvent`), cursores contextuais (`QCursor`) e sincronização de eventos com `WorkbenchController`.
- `sketchprint/geometry/curved_ops.py` *(headless)*: classificação de superfícies analíticas/NURBS, projeção de contornos em superfícies curvas, *imprinting* em face curva, `curved_push_pull` (radial e direcional, incluindo furo radial passante) e `shell_thickness`.
- `sketchprint/export/bom_cutlist.py` *(headless)*: cálculo de OBB, extração e agrupamento de BOM por `ComponentDef`, exportação `CSV`/`Markdown`/`JSON`.
- `sketchprint/export/export_2d.py` *(headless)*: planificação para plano XY, classificação de fios (`CUT_OUTER`, `CUT_INNER`, `POCKET`), compensação opcional de *kerf* e escritores nativos sem dependência pesada externa para `DXF` (analítico `LINE`/`ARC`/`CIRCLE`/`LWPOLYLINE`) e `SVG` `1:1 mm`.
- `sketchprint/export/nesting_2d.py` *(headless)*: motor de *nesting* 2D em chapas com controle de margem, *kerf* e trava de veio.
- `sketchprint/tools/surface_tools.py`: ferramenta `DrawOnSurfaceTool` (`SketchPrint_DrawOnSurface`) integrada ao `OverlayManager` e `VCB`.
- `sketchprint/tools/shell_tool.py`: ferramenta `ShellOffsetTool` (`SketchPrint_ShellOffset`) com seleção de faces abertas e `PostAdjust`.
- `sketchprint/tools/manufacturing_2d_commands.py`: comandos `CutListBOMCommand`, `Export2DCommand` e `Nesting2DCommand`.
- `sketchprint/ui/cutlist_dialog.py` e `sketchprint/ui/nesting_dialog.py`: diálogos `PySide6` com importação *lazy*.
- `tests/test_icons_compliance.py`, `tests/test_viewport_bridge.py`, `tests/test_curved_ops.py`, `tests/test_bom_export_2d.py`, `tests/test_nesting_2d.py`.

#### Arquivos Existentes Impactados
- `freecad/sketchprint/init_gui.py`: registrar os 5 novos comandos (`SketchPrint_DrawOnSurface`, `SketchPrint_ShellOffset`, `SketchPrint_CutListBOM`, `SketchPrint_Export2D`, `SketchPrint_Nesting2D`) nas toolbars e menus.
- `sketchprint/workbench_controller.py`: integrar `ViewportEventBridge`, refresh automático do `SpatialIndex`, cursores contextuais e registro das novas ferramentas no `ToolManager`.
- `sketchprint/tools/push_pull_tool.py` e `sketchprint/geometry/push_pull_ops.py`: rotear faces não-planas para `curved_ops.py` em vez de abortar com `NonPlanarFaceError` (mantendo fallback informativo apenas para superfícies degeneradas ou inválidas).
- Todos os arquivos de comando em `sketchprint/tools/` e `sketchprint/ui/preferences_page.py`: atualizar `"Pixmap"` para `get_icon_path("SP_<Nome>.svg")`.
- `sketchprint/objects/solid_proxy.py`, `group_proxy.py`, `component_proxy.py`, `guide_proxy.py`: retornar `SP_Tree_*.svg` nos respectivos `ViewProvider.getIcon()`.
- `sketchprint/core/i18n.py` e `Resources/translations/*.ts`: adicionar strings `v2.1.0` e suportar carga dos `.qm`.

---

## 7. Requisitos Não-Funcionais (`RNF-201` a `RNF-208`)

| ID | Categoria | Requisito Objetivo |
| :--- | :--- | :--- |
| `RNF-201` | **Qualidade Visual & Dual-Theme** | Todos os 50 ícones devem possuir `viewBox="0 0 64 64"`, contorno estrutural de alto contraste legível em temas Claro e Escuro, peso `<= 12 KB` cada e zero scripts/referências externas. |
| `RNF-202` | **Separação Headless (`RNF-010`)** | `curved_ops.py`, `bom_cutlist.py`, `export_2d.py` e `nesting_2d.py` não podem importar `FreeCADGui`, `PySide6` ou `pivy` no topo do arquivo e devem rodar integralmente em `FreeCADCmd`. |
| `RNF-203` | **Precisão 2D (CNC / Laser)** | Planificação e exportação `DXF`/`SVG` devem manter precisão dimensional `<= 1e-3 mm` e preservar `Part.Circle`/`Part.ArcOfCircle` como entidades circulares/arcos exatos sempre que aplicável. |
| `RNF-204` | **Performance Interativa & Nesting** | `ViewportEventBridge` + `SpatialIndex` devem operar a `>= 30 FPS` até 500 faces; *nesting* 2D de até 100 peças deve concluir em `<= 2,0 s`. |
| `RNF-205` | **Resiliência OCCT** | Falhas em `BRepOffset` / `makeThickness` / projeção curva devem acionar `abortTransaction()` preservando intacta a geometria anterior e exibindo diagnóstico claro. |
| `RNF-206` | **Portabilidade `.FCStd`** | Modelos com recursos `v2.1` continuam abrindo normalmente em FreeCAD sem o addon instalado (geometria armazenada em `Part.Shape` padrão). |
| `RNF-207` | **Zero Dependências Externas Obrigatórias** | Escritores `DXF`/`SVG` e algoritmo de `Nesting 2D` devem funcionar nativamente apenas com Python padrão + bibliotecas embarcadas do FreeCAD (sem exigir `ezdxf` ou `shapely` instalados pelo usuário). |
| `RNF-208` | **Retrocompatibilidade de Comandos e Macros** | Os nomes internos de comandos `v2.0` e aliases `v1.0` (`SketchPrint_PrintExport`, `QuickDraw.svg`, `PushPull.svg`, `PrintExport.svg`) permanecem funcionais sem quebra. |

---

## 8. Casos de Borda, Riscos Técnicos e Mitigações

| Risco / Caso de Borda | Impacto | Estratégia de Mitigação |
| :--- | :---: | :--- |
| **Auto-interseção de `BRepOffset` ao retrair cilindro/esfera ou `makeThickness` com raio menor que a espessura** | Alto | Verificar raios de curvatura principais (`Surface.curvature()`) antes de executar; aplicar guarda de raio mínimo (`r + d > VERTEX_TOL`) e usar `makeThickness` com `Join = Intersection` e `abortTransaction()` em `Part.OCCError`. |
| **Arestas de costura (*Seam Edges*) em faces cilíndricas/esféricas durante *Draw on Surface* e `Curved Push/Pull`** | Médio/Alto | Reaproveitar e estender o tratamento de *seam edges* já validado em `manifold_check.py`; rotacionar ou particionar contornos que cruzem exatamente a costura paramétrica `u = 0 / 2π` antes do *splitting*. |
| **Peças não-prismáticas (esculturas/curvas orgânicas) enviadas ao fluxo de Nesting 2D / DXF** | Médio | `bom_cutlist.py` classifica peças como `Planar/Sheet` vs. `3D Volume`; peças sem face planar dominante exibem aviso claro e permitem optar entre projeção da silhueta XY (*shadow outline*) ou exclusão do corte 2D. |
| **Conflito entre `ViewportEventBridge` (cliques de ferramenta) e órbita/pan do usuário na viewport** | Alto | Interceptar cliques esquerdos apenas quando uma ferramenta ativa de desenho/edição estiver em operação; repassar imediatamente eventos do botão do meio, roda do mouse e modificadores de navegação (`SketchUp Navigation` ou `CAD/Blender/Gesture`). |
| **Escala HiDPI / Retina no macOS e Windows ao gerar `QCursor` a partir de SVG** | Baixo/Médio | Renderizar `QSvgRenderer` respeitando `devicePixelRatio` da janela ativa (`32×32` lógico @2x = `64×64` físico) com *hotspot* escalado proporcionalmente. |

---

## 9. Estratégia de Testes, QA e Critérios de Release (`v2.1.0`)

### 9.1 Novas Suítes Automatizadas (`tests/`)

1. **`tests/test_icons_compliance.py`** *(Python puro no CI)*:
   - Valida sintaxe XML, `viewBox="0 0 64 64"`, tamanho `<= 12 KB`, ausência de scripts/URLs externas e uso seguro de cores em todos os SVGs de `Resources/icons/`.
   - Verifica mapeamento 1-para-1 entre comandos de `init_gui.py` e ícones exclusivos.
2. **`tests/test_viewport_bridge.py`** *(Python puro / mocks Coin3D)*:
   - Valida ciclo attach/detach sem vazamento de callbacks, filtragem de botão do meio (navegação preservada), disparo de duplo clique e refresh do `SpatialIndex` ao mudar `ContextStack`.
3. **`tests/test_curved_ops.py`** *(Headless `FreeCADCmd`)*:
   - `Curved Push/Pull` positivo/negativo em cilindro inteiro e em sub-face impressa; furo radial passante em tubo oco validado pelo `manifold_check`; bloqueio seguro ao colapsar raio (`r + d <= 0`); `Draw on Surface` em cilindro; `Shell / makeThickness` em bloco e cilindro.
4. **`tests/test_bom_export_2d.py`** *(Headless `FreeCADCmd`)*:
   - BOM de peças rotacionadas no espaço 3D via OBB e agrupamento por `App::Link`; geração `CSV`/`Markdown`; planificação XY e validação geométrica de `DXF` e `SVG` em escala `1:1` (preservação de `CIRCLE`/`ARC` analíticos e camadas `CUT_OUTER`/`CUT_INNER`/`POCKET`).
5. **`tests/test_nesting_2d.py`** *(Python puro + `FreeCADCmd`)*:
   - Verificação de zero sobreposições entre peças aninhadas, respeito rigoroso a margem de chapa e *kerf*, respeito à trava de direção de veio (`0°`), paginação automática em múltiplas chapas e geração de `DXF`/`SVG` multi-chapa.

### 9.2 Matriz de QA Manual em GUI (Linux, macOS, Windows)

- **Temas Claro e Escuro + HiDPI**: inspecionar todas as 5 toolbars, Tree View e 3 docks verificando distinção instantânea dos 50 ícones e legibilidade dos cursores.
- **Execução das Jornadas**: validar as 4 jornadas da v2.0 (`docs/PRD.md §2`) + as 4 jornadas da v2.1 (`Seção 2` deste PRD) end-to-end na GUI real do FreeCAD 1.0+/1.1+.

### 9.3 Critérios de Release (`v2.1.0`)

- **100%** dos testes da baseline `v2.0.0` (69 testes) + todas as novas suítes `v2.1.0` verdes no `ci.yml` e em `FreeCADCmd`.
- Zero imports de GUI em módulos *headless* (`RNF-010` / `RNF-202`).
- Paridade estrita da versão `2.1.0` entre tag Git (`2.1.0`), `package.xml`, `pyproject.toml`, `sketchprint/__init__.py`, `__init__.py` e seção `## [2.1.0]` em `CHANGELOG.md`, permitindo publicação automática pelo workflow `.github/workflows/release.yml`.

---

## 10. Roadmap de Implementação por Milestones (`M7`–`M10`) & Delegação

### 10.1 Cronograma de Milestones

| Milestone | Escopo Principal | Requisitos Cobertos | Critério de Saída |
| :--- | :--- | :--- | :--- |
| **M7 — Icon System `64×64` & Cursores** | Criação dos 50 ícones `SP_*.svg` + atualização dos 4 legados para `64×64` Dual-Theme, ícones da Tree View e painéis, mapeamento em todos os comandos/proxies, cursores contextuais e `test_icons_compliance.py` | `RF-201`..`RF-203`, `RNF-201`, `RNF-208` | Zero ícones repetidos nas toolbars, aprovação visual em Light/Dark e `test_icons_compliance.py` 100% verde no CI. |
| **M8 — Ponte GUI Viewport, Sync & i18n `.qm`** | `ViewportEventBridge` Coin3D/Pivy, auto-sync `SpatialIndex` com `ContextStack`, destaque hover ao vivo, compilação `.ts` → `.qm` (`pt_BR`/`en_US`), `test_viewport_bridge.py` e QA das 4 jornadas v2.0 em GUI | `RF-204`..`RF-206`, `RNF-204` | Modelagem interativa completa operando direto pelo mouse na viewport FreeCAD a ≥ 30 FPS e tradução `.qm` ativa. |
| **M9 — Superfícies Curvas & Shell 3D** | `curved_ops.py` (projeção, imprinting curvo, `Curved Push/Pull` radial/direcional, furo radial passante, `makeThickness`), `DrawOnSurfaceTool`, `ShellOffsetTool`, atualização de `PushPullTool` e `test_curved_ops.py` | `RF-210`..`RF-212`, `RNF-202`, `RNF-205` | Furos radiais, ressaltos em cilindros/esferas e cascas finas aprovados como *manifold* em `FreeCADCmd` e `STEP`. |
| **M10 — BOM, Exportação 2D (`DXF`/`SVG`), Nesting & Release `v2.1.0`** | `bom_cutlist.py`, `export_2d.py`, `nesting_2d.py`, comandos e diálogos `CutListDialog`/`NestingDialog`, `test_bom_export_2d.py`, `test_nesting_2d.py`, QA final multi-OS e release `2.1.0` | `RF-213`..`RF-215`, `RNF-203`, `RNF-207` | BOM agrupada por `ComponentDef`, `DXF`/`SVG` 1:1 validados em escala e nesting multi-chapa sem colisões; release `v2.1.0` publicada. |

### 10.2 Delegação aos Subagentes Especialistas

| Subagente (`AGENTS.md`) | Responsabilidade na `v2.1.0` | Skills Associados |
| :--- | :--- | :--- |
| `sketchprint-geometry-engineer` | `curved_ops.py` (`Curved Push/Pull`, furo radial passante, projeção e *imprinting* em curva, `Shell / makeThickness`) e integração headless com `push_pull_ops.py`. | `brep-direct-modeling`, `freecad-headless-testing` |
| `sketchprint-viewport-engineer` | `ViewportEventBridge` (`event_bridge.py`), auto-sync `SpatialIndex` com `ContextStack`, cursores `QCursor` e previews Coin3D curvos no `OverlayManager`. | `coin3d-inference-engine` |
| `sketchprint-tools-engineer` | `DrawOnSurfaceTool`, `ShellOffsetTool`, evolução do `PushPullTool` para faces curvas + `Shift`/`Ctrl`/`PostAdjust` na VCB. | `vcb-and-interactive-tools` |
| `sketchprint-ui-export-engineer` | Pacote de **50 ícones SVG `64×64`**, atualização dos `ViewProvider.getIcon()` e `"Pixmap"`, `.qm` i18n, `bom_cutlist.py`, `export_2d.py` (`DXF`/`SVG`), `nesting_2d.py`, diálogos Qt e paridade de release `2.1.0`. | `groups-components-context`, `slicer-export-validation` |
| `sketchprint-qa-reviewer` | `test_icons_compliance.py`, `test_viewport_bridge.py`, `test_curved_ops.py`, `test_bom_export_2d.py`, `test_nesting_2d.py`, auditoria `RNF-010`/`RNF-202` e verificação final de `package.xml`/`CHANGELOG.md`. | `freecad-headless-testing` |
