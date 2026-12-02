# PRD — SketchPrint v2.0 para FreeCAD

**Produto:** SketchPrint Workbench (`v2.0.0`)  
**Plataforma Alvo:** FreeCAD 1.0+ (PySide6, Python 3.10+, OpenCASCADE, Coin3D/Pivy)  
**Sistemas Operacionais:** Linux, macOS e Windows  
**Licença:** LGPL-2.1-or-later  
**Repositório:** `https://github.com/ymtec90/SketchPrint`  
**Status do Documento:** Aprovado para Implementação (Baseline v2.0)  
**Data:** 2026-11-30

---

## Sumário

1. [Resumo Executivo e Contexto](#1-resumo-executivo-e-contexto)
2. [Personas, Casos de Uso e Jornadas End-to-End](#2-personas-casos-de-uso-e-jornadas-end-to-end)
3. [Escopo, Não-Objetivos e Matriz de Fases](#3-escopo-não-objetivos-e-matriz-de-fases)
4. [Modelo Conceitual: Geometria Direta B-Rep, Contexto Ativo, Grupos e Componentes](#4-modelo-conceitual-geometria-direta-b-rep-contexto-ativo-grupos-e-componentes)
5. [Motor de Inferência (Snap Engine) e Caixa de Medidas (VCB)](#5-motor-de-inferência-snap-engine-e-caixa-de-medidas-vcb)
6. [Especificação Funcional Detalhada por Ferramenta (`RF-001` a `RF-024`)](#6-especificação-funcional-detalhada-por-ferramenta-rf-001-a-rf-024)
7. [UX, Interface do Workbench, Atalhos e Navegação](#7-ux-interface-do-workbench-atalhos-e-navegação)
8. [Arquitetura Técnica no FreeCAD 1.0+](#8-arquitetura-técnica-no-freecad-10)
9. [Requisitos Não-Funcionais (`RNF-001` a `RNF-010`)](#9-requisitos-não-funcionais-rnf-001-a-rnf-010)
10. [Casos de Borda, Riscos Técnicos e Mitigações](#10-casos-de-borda-riscos-técnicos-e-mitigações)
11. [Estratégia de Testes e Verificação](#11-estratégia-de-testes-e-verificação)
12. [Roadmap de Implementação por Milestones](#12-roadmap-de-implementação-por-milestones)
13. [Glossário SketchUp ↔ FreeCAD / OpenCASCADE](#13-glossário-sketchup--freecad-opencascade)

---

## 1. Resumo Executivo e Contexto

### 1.1 Diagnóstico da Versão Atual (`v1.0.0`)

O **SketchPrint v1.0.0** estabeleceu uma prova de conceito funcional para reduzir o atrito entre esboço, extrusão e fatiamento 3D no FreeCAD por meio de três comandos registrados em [`InitGui.py`](../InitGui.py):

- [`QuickDraw.py`](../QuickDraw.py) (`SketchPrint_QuickDraw`): instancia um `Sketcher::SketchObject` ancorado via `AttachmentSupport` (`FlatFace`) na face plana selecionada (ou plano XY) e ativa o modo de edição do Sketcher.
- [`PushPull.py`](../PushPull.py) (`SketchPrint_PushPull`): solicita um valor via diálogo modal (`QInputDialog.getDouble`), cria `Part::Extrusion` na normal (ou oposta) do sketch e executa `Part::Fuse` (positivo) ou `Part::Cut` (negativo), ocultando objetos anteriores na árvore.
- [`PrintExport.py`](../PrintExport.py) (`SketchPrint_PrintExport`): exporta o primeiro objeto selecionado para `sketchprint_export.stl` em `/tmp` via `Mesh.export` e invoca `prusa-slicer` via `subprocess.Popen`.
- Manifesto [`package.xml`](../package.xml): registra o workbench `SketchPrintWorkbench` sob licença `LGPL-2.1-or-later`.

Embora funcional para fluxos simples, a arquitetura da v1.0.0 apresenta limitações estruturais severas que impedem a experiência fluida do SketchUp e o uso em projetos reais de arquitetura, marcenaria, mecânica e impressão 3D avançada:

1. **Entrada modal bloqueante**: `PushPull.py` interrompe o fluxo visual na viewport com `QInputDialog.getDouble`, sem arraste interativo 3D na tela, sem preview em tempo real e sem repetição rápida por duplo clique.
2. **Ausência de desenho direto e divisão de faces (*face imprinting*)**: todo desenho 2D depende de entrar/sair do editor isolado do `Sketcher`; não é possível riscar uma linha diretamente sobre uma face 3D para dividi-la em duas regiões independentes e empurrar apenas uma metade.
3. **Ausência de Motor de Inferência e VCB**: não há snap visual 3D colorido (Endpoint, Midpoint, On Face, Parallel, Perpendicular, travas de eixo `Shift`/setas) nem entrada numérica contínua em barra de medidas (VCB) com ajuste pós-operação.
4. **Árvore de objetos poluída por booleanas encadeadas**: cada `Push/Pull` cria novos nós `PushPull_Extrusion` + `PushPull_Fuse`/`PushPull_Cut` empilhados, degradando desempenho e aumentando risco de quebra topológica em edições longas.
5. **Falta de isolamento organizacional**: não há Grupos, Componentes instanciados sincronizados (`App::Link`), Tags/camadas, materiais por face ou ferramentas de construção (Trena, Transferidor, Cotas 3D).
6. **Ponte de fabricação restrita**: `PrintExport.py` assume principalmente `prusa-slicer` no `PATH`, exporta apenas STL fixo no diretório temporário sem validação *manifold*, sem 3MF/STEP e sem perfis configuráveis para OrcaSlicer, Bambu Studio ou Cura.

### 1.2 Visão do Produto (`v2.0.0`)

Transformar o **SketchPrint** em um **Workbench completo de Modelagem Direta B-Rep estilo SketchUp dentro do FreeCAD 1.0+**, atendendo com igual rigor **arquitetura, marcenaria, engenharia mecânica rápida e impressão 3D**.

O usuário desenha diretamente no espaço 3D e sobre superfícies planas existentes com inferência inteligente instantânea, divide faces automaticamente ao fechar contornos coplanares, manipula volumes em tempo real com Push/Pull, Mover, Rotacionar, Escalar e Follow Me, organiza montagens em Grupos e Componentes sincronizados, e exporta peças validadas (*manifold*) em 1 clique para fatiadores modernos ou em formatos industriais (`3MF`, `STL`, `STEP`).

### 1.3 Diferenciais Competitivos

| Dimensão | SketchUp Tradicional | FreeCAD Nativo (`Sketcher` + `PartDesign`) | SketchPrint v2.0 (sobre FreeCAD 1.0+) |
| :--- | :--- | :--- | :--- |
| **Precisão de Curvas** | Polígonos facetados (ex.: 24 segmentos) | Curvas analíticas B-Rep (OpenCASCADE) | **Curvas analíticas B-Rep exatas** (zero facetas em STEP/STL); polígono facetado opcional |
| **Velocidade de Esboço Direto** | Altíssima (desenho direto na viewport + inferência) | Baixa/média (selecionar plano -> criar sketch -> restringir -> fechar -> Pad/Pocket) | **Altíssima** (desenho 3D direto, face splitting automático e Push/Pull em 1 clique) |
| **Árvore e Edição** | Enxuta (Contextos, Grupos, Componentes) | Histórico paramétrico longo (sujeito a atenção topológica) | **Árvore enxuta de sólidos diretos** + Undo/Redo atômico + Grupos/Componentes (`App::Link`) |
| **Licença e Soberania** | Proprietário / assinatura web ou desktop | Open Source (`LGPL-2.0+`) | **100% Open Source (`LGPL-2.1-or-later`)**, local, sem assinatura ou lock-in |
| **Interoperabilidade CAD/CAM** | Exportação limitada na versão gratuita | Ecossistema completo (`Part`, `TechDraw`, `CAM`, `BIM`, `FEM`) | **Total**: objetos são `Part::FeaturePython` com `.Shape` OCCT nativo + bridge `QuickSketch` |

### 1.4 Métricas de Sucesso (KPIs)

- **Eficiência Operacional**: redução de ≥ 60% no número de cliques e trocas de contexto para modelar uma peça com rebaixo + furo passante quando comparado ao fluxo `PartDesign` padrão.
- **Fluidez Visual**: taxa de atualização de inferência + preview Coin3D ≥ 30 FPS em modelos de até 500 faces e ≥ 60 FPS em modelos simples (< 100 faces).
- **Confiabilidade Geométrica**: ≥ 99% das exportações originadas de sólidos fechados no SketchPrint aprovadas no validador *manifold* (`Shape.isClosed()`, `Shape.isValid()`, sem arestas nuas ou auto-interseções).
- **Fidelidade de Atalhos e VCB**: 100% das ferramentas principais acionáveis por atalho de 1 tecla na viewport 3D e 100% das operações dimensionais ajustáveis pós-operação via VCB sem abrir diálogo modal.

---

## 2. Personas, Casos de Uso e Jornadas End-to-End

### 2.1 Persona 1 — Maker / Entusiasta de Impressão 3D ("Lucas")
- **Perfil**: projeta cases eletrônicos, suportes, organizadores e adaptadores mecânicos em casa; imprime em Bambu Lab, Prusa ou Voron usando OrcaSlicer / Bambu Studio / PrusaSlicer.
- **Dores**: odeia criar 6 sketches separados para fazer encaixes e furos simples no FreeCAD; frustra-se com STL facetado vindo do SketchUp Free.
- **Jornada End-to-End (Case para placa eletrônica)**:
  1. Pressiona `R`, digita `90,60` + `Enter` na VCB para criar a base retangular no plano XY.
  2. Pressiona `P`, arrasta para cima, digita `25` + `Enter`.
  3. Pressiona `F` (Offset) na face superior, clica e digita `2.4` + `Enter` para criar a parede; usa `P` na face interna, empurra para baixo e digita `-22` + `Enter` (cavidade interna).
  4. Na face lateral, pressiona `C`, usa inferência de *Midpoint* e *From-Point* para posicionar um furo circular exato de raio `5mm`, e usa `P` arrastando até a face interna oposta — o furo passante abre automaticamente e limpo.
  5. Aplica `Chanfro/Fillet` rápido de `1.5mm` nas quinas externas.
  6. Clica em **Export to Slicer**: o validador confirma sólido estanque (*manifold*) e envia `3MF` diretamente para o OrcaSlicer configurado.

### 2.2 Persona 2 — Marceneiro / Projetista de Móveis ("Carla")
- **Perfil**: projeta armários planejados, mesas, estantes e gabinetes de cozinha em MDF/compensado com espessuras padrão (`15mm`, `18mm`).
- **Dores**: precisa duplicar painéis idênticos com furações sincronizadas, trabalhar em unidades mistas (`mm` e `cm`), medir vãos internos rapidamente e aplicar cores/materiais por chapa.
- **Jornada End-to-End (Estante modular com prateleiras)**:
  1. Desenha uma lateral `400,2000`, `P` para `18mm`, seleciona tudo (triplo clique) e converte em **Componente** (`Lateral_18mm`).
  2. Usa `M` + `Ctrl` (cópia) com trava no eixo X (`→`), move `800mm` e cria o outro lado.
  3. Desenha uma prateleira entre as faces internas usando snaps de *Endpoint*, transforma em Componente (`Prateleira`), copia com `M` + `Ctrl` do topo à base e digita `/4` para distribuir 4 prateleiras equidistantes automaticamente.
  4. Dá duplo clique em uma prateleira (entra no contexto do Componente), faz um rasgo traseiro para fundo de `6mm` com `L` + `P`; todas as instâncias via `App::Link` atualizam simultaneamente.
  5. Usa `T` (Trena) para conferir o vão livre e `Cotas 3D` para documentar medidas principais; aplica materiais de madeira/branco com `B`.

### 2.3 Persona 3 — Arquiteto / Designer de Interiores ("Rafael")
- **Perfil**: modela estudos volumétricos, plantas baixas levantadas em 3D, esquadrias, mobiliário e layout de ambientes.
- **Dores**: ferramentas BIM tradicionais são rígidas para concepção inicial rápida; SketchUp pago tem custo recorrente elevado.
- **Jornada End-to-End (Estudo de ambiente e aberturas)**:
  1. Cria laje base com `R` em metros (`6.5m, 4.2m`) e `P` (`15cm`).
  2. Usa `F` (Offset) de `15cm` na laje para delimitar paredes perimetrais e `P` para `2.80m` de pé-direito.
  3. Desenha retângulos diretamente nas faces das paredes para janelas e portas usando guias da Trena (`T`) e inferência paralela; usa `P` empurrando até a face oposta da parede para abrir vãos passantes limpos.
  4. Organiza paredes, esquadrias e mobiliário em **Grupos** atribuídos a **Tags** (`01_Alvenaria`, `02_Esquadrias`, `03_Mobiliario`) para alternar visibilidade rapidamente.
  5. Usa `Follow Me` para extrudar rodapés e sancas ao longo do perímetro das paredes.

### 2.4 Persona 4 — Projetista Mecânico Rápido ("Helena")
- **Perfil**: desenvolve gabaritos (*jigs*), suportes de sensores, flanges e protótipos usinados ou impressos para integração com montagens STEP no FreeCAD.
- **Dores**: precisa de geometria analítica real (cilindros e arcos perfeitos, sem facetas) para exportar em `STEP` e usar em `Part`/`Assembly`/`TechDraw`.
- **Jornada End-to-End (Suporte em L com nervura e furos)**:
  1. Desenha perfil em L com `L` + VCB usando travas de eixo (`→`, `↑`) e `P` para espessura `40mm`.
  2. Usa `C` na aba horizontal (círculo B-Rep analítico `Ø8.5mm`), replica com `M` + `Ctrl` + `*2`, e abre furos passantes com `P`.
  3. Cria chanfros/raios `3mm` nas arestas de transição e une com um bloco auxiliar usando **Booleana União** entre Grupos.
  4. Exporta o resultado em `STEP` (mantendo superfícies cilíndricas exatas) ou cria um esboço refinado com o bridge `QuickSketch` para continuar em `PartDesign`.

---

## 3. Escopo, Não-Objetivos e Matriz de Fases

### 3.1 Escopo da `v2.0.0` (MVP Completo Estilo SketchUp Make + Ponte Fabricação)

| Categoria | Itens Incluídos na `v2.0.0` |
| :--- | :--- |
| **Motor Geométrico** | Modelagem Direta B-Rep (OpenCASCADE), Contexto Ativo (*sticky geometry*), auto-fechamento de faces planas, *face imprinting/splitting*, fusão de faces coplanares ao apagar arestas, curvas analíticas (`Circle`, `ArcOfCircle`), Undo/Redo atômico por transação. |
| **Inferência & VCB** | Snaps completos (Endpoint, Midpoint, On Edge, On Face, Center, Quadrant, Intersection, Guide), eixos X/Y/Z, Paralelo/Perpendicular/Tangente/Bissetriz, *From-Point tracking*, travas `Shift` e Setas, VCB com `FreeCAD.Units` e ajuste pós-operação. |
| **Seleção & Organização** | Seleção clique / duplo / triplo / box inclusão vs. cruzamento; Grupos isolados; Componentes (`App::Link`) com edição *in-place*; Tags/Etiquetas; Materiais/Cores por face ou objeto (`B`). |
| **Desenho 2D / Superfície** | Linha (`L`), Retângulo (`R`), Retângulo Rotacionado, Círculo (`C`), Arco 2 e 3 pontos (`A`), Polígono (`Ns`), Offset em Face (`F`). |
| **Edição 3D** | Push/Pull interativo (`P`, duplo clique, furo passante, `Ctrl`), Mover/Copiar (`M` + `*N`/`/N`), Rotacionar/Copiar (`Q` + `*N`/`/N`), Escalar (`S`, 26 alças, `-1` espelho), Follow Me, Borracha (`E` + `Shift`), Chanfro/Fillet rápido, Booleanas entre Grupos/Sólidos. |
| **Construção & Anotação** | Trena / Linhas-Guia (`T`, com redimensionamento de escala), Transferidor, Cotas 3D (`Dimensions`). |
| **Fabricação & Bridge** | Export to Slicer configurável (PrusaSlicer, OrcaSlicer, Bambu Studio, Cura), exportação `3MF`/`STL`/`STEP`, Validador *Manifold* visual, comando bridge `QuickSketch` (compatibilidade v1.0). |
| **Plataforma & UX** | Linux, macOS e Windows; FreeCAD 1.0+ (PySide6); atalhos de 1 tecla isolados à viewport 3D; navegação FreeCAD padrão + preset opcional *SketchUp Navigation*; i18n `pt-BR` / `en-US`. |

### 3.2 Fora do Escopo na `v2.0.0` (Roadmap Futuro)

| Funcionalidade | Versão Alvo | Justificativa |
| :--- | :---: | :--- |
| Push/Pull radial/normal em faces cilíndricas e desenho projetado em superfícies curvas (*Tools on Surface*) | **v2.1** | Exige algoritmos específicos de projeção UV/geodésica e offset de superfícies não-planas sem comprometer estabilidade da v2.0. |
| Exportação 2D vetorial (`DXF`/`SVG`), planificação para corte laser/CNC e *nesting* de chapas | **v2.1** | Expansão natural para marcenaria após estabilização de Grupos/Componentes e faces B-Rep. |
| Planos de Corte (*Section Planes*) interativos e Cenas / Câmeras salvas | **v2.2** | Recursos focados em apresentação arquitetônica avançada. |
| Texturização UV com imagens raster (madeira, tijolo) e Sandbox/Terrenos orgânicos | **v2.2+** | Depende de mapeamento UV avançado no Coin3D fora do escopo B-Rep core. |

### 3.3 Estratégia de Migração da `v1.0.0` para `v2.0.0`

- `SketchPrint_QuickDraw` (v1.0): substituído no fluxo principal pelas ferramentas de desenho direto na viewport (`Linha`, `Retângulo`, `Círculo`, `Arco`, `Offset`). O comportamento antigo é preservado como comando secundário **`SketchPrint_QuickSketch`** (Bridge para `Sketcher::SketchObject`) no menu/toolbar avançada para usuários que desejam combinar desenho paramétrico do FreeCAD.
- `SketchPrint_PushPull` (v1.0): substituído integralmente pelo novo comando interativo **`SketchPrint_PushPull`** (`P`), com arraste Coin3D e operação B-Rep direta (sem criar cadeias `Part::Extrusion` + `Part::Fuse`/`Part::Cut` na árvore).
- `SketchPrint_PrintExport` (v1.0): evoluído para **`SketchPrint_ExportSlicer`** mantendo a simplicidade de 1 clique, agora com validação *manifold*, suporte a `3MF`/`STL`/`STEP` e perfis configuráveis para múltiplos fatiadores em Linux, macOS e Windows.
- Arquivos `.FCStd` criados na v1.0 continuam 100% compatíveis: seus sólidos existentes podem ser convertidos em `SketchPrint::Solid` / `Group` com 1 ação ao aplicar qualquer ferramenta direta sobre suas faces.

---

## 4. Modelo Conceitual: Geometria Direta B-Rep, Contexto Ativo, Grupos e Componentes

### 4.1 Regras de Geometria Pegajosa (*Sticky Geometry*) no Contexto Ativo

Dentro de um mesmo **Contexto Ativo** (seja o contexto raiz do documento ou o interior de um Grupo/Componente em edição):

1. **Auto-fechamento de faces**: sempre que uma nova aresta fecha um circuito fechado coplanar de arestas (com tolerância angular/planar definida em `RNF-002`), o motor gera automaticamente uma `Part.Face` válida preenchendo o loop.
2. **Divisão automática de faces (*Face Imprinting / Splitting*)**: desenhar uma aresta, retângulo, círculo, arco, polígono ou offset sobre uma face plana existente divide a face hospedeira em sub-faces independentes e topologicamente conectadas (compartilhando a nova aresta de fronteira).
3. **Arestas livres (*Wireframes*)**: arestas soltas ou circuitos abertos coexistem no mesmo `SketchPrint::Solid` como `Part.Edge` válidas até fecharem um contorno ou serem apagadas.
4. **Cura / Fusão coplanar**: ao apagar (`E`) uma aresta interna que separa duas faces perfeitamente coplanares e do mesmo material (ou sem material distinto), as duas faces fundem-se novamente em uma única face limpa (usando união coplanar e `removeSplitter()` controlado).
5. **Conversão automática de sólidos legados**: se o usuário aplicar uma ferramenta de desenho ou `Push/Pull` sobre um sólido `Part::Feature` ou `PartDesign::Body` comum do FreeCAD fora do SketchPrint, o addon pergunta ou oferece conversão não-destrutiva (ou encapsula uma cópia `SketchPrint::Solid` mantendo o original oculto, conforme preferência do usuário).

### 4.2 Modelo de Objetos no Documento FreeCAD

Para garantir árvore enxuta, interoperabilidade nativa e abertura segura de arquivos `.FCStd` mesmo em instalações sem o addon:

| Tipo Lógico SketchPrint | Implementação FreeCAD | Propriedades Principais | Papel na Árvore |
| :--- | :--- | :--- | :--- |
| **Contexto / Geometria Solta** (`SketchPrint::Solid`) | `Part::FeaturePython` | `Shape` (`Part.Shape` composto por sólidos, shells, faces planas e arestas livres), `FaceMaterials` (mapa índice/hash de face -> material/cor), `Tag` (`String`), `SketchPrintType = "Solid"` | Armazena toda a geometria "pegajosa" daquele contexto em um único objeto limpo. |
| **Grupo** (`SketchPrint::Group`) | `App::Part` (ou `Part::FeaturePython` container com `Placement` + `Group`) contendo um ou mais `SketchPrint::Solid` e subgrupos | `Placement`, `Tag`, `MaterialOverride`, `SketchPrintType = "Group"` | Isola geometria: nada fora do Grupo gruda ou divide faces internas até entrar no contexto. |
| **Definição de Componente** (`SketchPrint::ComponentDef`) | Objeto mestre armazenado em container oculto/dedicado `ComponentsLibrary` (ou selecionado como protótipo) | `ComponentName`, `Description`, `AxesPlacement`, `Members` | Fonte única da verdade geométrica para todas as instâncias ligadas. |
| **Instância de Componente** (`SketchPrint::ComponentInstance`) | `App::Link` apontando para `ComponentDef` | `LinkedObject`, `Placement`, `Scale`, `Tag`, `MaterialOverride` | Sincroniza automaticamente todas as alterações feitas dentro de qualquer instância; suporta "Tornar Único". |
| **Entidades de Construção** (`GuideLine`, `GuidePoint`, `Dim3D`) | `App::FeaturePython` com `ViewProvider` Coin3D customizado | `Origin`, `Direction`, `StartPoint`, `EndPoint`, `Offset`, `Tag` | Renderização vetorial leve tracejada/cotada sem poluir a geometria B-Rep exportável. |

### 4.3 Edição *In-Place* de Contextos

- **Duplo clique** com a ferramenta Selecionar (`Space`) sobre um Grupo ou Instância de Componente ativa aquele contexto como **Contexto Ativo** na pilha de edição (`ContextStack`).
- **Feedback Visual**: uma caixa delimitadora tracejada sutil envolve o contexto ativo; o restante do modelo fica visualmente esmaecido (*fade* configurável, padrão 35% de saturação/opacidade) ou temporariamente oculto (*Hide Rest of Model* via preferência/atalho).
- **Saída do Contexto**: pressionar `Esc` (quando nenhuma ferramenta secundária estiver em meio de operação) ou dar duplo clique em área vazia da viewport sobe um nível na `ContextStack` até retornar ao contexto raiz.
- **Instâncias sincronizadas**: editar dentro de uma instância de Componente modifica o `SketchPrint::ComponentDef` subjacente, refletindo em tempo real em todos os `App::Link` espalhados pelo modelo.

### 4.4 Interoperabilidade com Workbenches Nativos do FreeCAD

- Como todo `SketchPrint::Solid` expõe um `Shape` padrão do OpenCASCADE (`Part.Shape`), usuários podem imediatamente gerar pranchas técnicas no **TechDraw**, gerar percursos CNC no **CAM**, executar análises no **FEM**, ou usar operações de **Part** / **BIM** / **Draft**.
- O comando bridge **`QuickSketch`** permite abrir o editor paramétrico nativo `Sketcher::SketchObject` sobre qualquer face plana de um `SketchPrint::Solid` ou Grupo quando restrições geométricas complexas forem necessárias.

---

## 5. Motor de Inferência (Snap Engine) e Caixa de Medidas (VCB)

### 5.1 Catálogo de Inferências e Snaps

O Motor de Inferência opera continuamente durante o movimento do ponteiro na viewport 3D, combinando *raycasting* B-Rep/Coin3D, projeção em plano de trabalho dinâmico e índice espacial dos vértices/arestas do contexto ativo e de contextos vizinhos visíveis.

| Categoria | Tipo de Inferência | Cor Hex | Marcador Coin3D | Tooltip na Viewport | Prioridade |
| :--- | :--- | :---: | :--- | :--- | :---: |
| **Ponto** | `Endpoint` (Vértice) | `#2E7D32` (Verde) | Círculo preenchido | `Endpoint` / `Extremidade` | 1 (Mais alta) |
| **Ponto** | `Intersection` (Cruzamento real ou virtual) | `#111111` (Preto/Branco contorno) | Cruz `X` | `Intersection` / `Interseção` | 2 |
| **Ponto** | `Midpoint` (Ponto médio da aresta) | `#00ACC1` (Ciano) | Círculo vazado espesso | `Midpoint` / `Ponto Médio` | 3 |
| **Ponto** | `Center` / `Quadrant` (Centro ou quadrante de círculo/arco) | `#558B2F` (Verde-oliva) | Alvo circular | `Center` / `Quadrant` | 4 |
| **Ponto** | `GuidePoint` / `OnGuide` (Ponto ou linha-guia) | `#424242` (Grafite) | Losango tracejado | `Guide Point` / `On Guide` | 5 |
| **Ponto** | `OnEdge` (Sobre aresta ou curva) | `#E53935` (Vermelho) | Quadrado | `On Edge` / `Na Aresta` | 6 |
| **Ponto** | `OnFace` (Sobre face plana ou curva) | `#1E88E5` (Azul) | Losango | `On Face` / `Na Face` | 7 |
| **Direção** | `OnAxisX` (Eixo Vermelho) | `#E53935` (Vermelho) | Linha contínua/tracejada | `On Red Axis` | 8 |
| **Direção** | `OnAxisY` (Eixo Verde) | `#43A047` (Verde) | Linha contínua/tracejada | `On Green Axis` | 8 |
| **Direção** | `OnAxisZ` (Eixo Azul) | `#1E88E5` (Azul) | Linha contínua/tracejada | `On Blue Axis` | 8 |
| **Relacional** | `Parallel` / `Perpendicular` / `Tangent` / `Bisector` | `#D81B60` (Magenta) | Linha magenta + ícone | `Parallel` / `Perpendicular` / `Tangent` | 6 |
| **Relacional** | `FromPoint` (Rastreamento por hover ~300 ms) | Cor do eixo ou `#D81B60` | Linha pontilhada de alinhamento | `From Point` | 7 |
| **Geométrica** | `Square` / `GoldenSection` (Retângulo) | `#424242` (Grafite) | Diagonal pontilhada | `Square` / `Golden Section` | 9 |
| **Geométrica** | `HalfCircle` (Arco) | `#00ACC1` (Ciano) | Símbolo semicírculo | `Half Circle` | 9 |

### 5.2 Travas de Inferência (Keyboard Locks)

- **`Shift` (segurar)**: trava a direção linear atual (eixo X/Y/Z, paralelo, perpendicular) ou o plano da face sob o cursor enquanto projeta a distância em direção a qualquer outro ponto de referência 3D (ex.: extrudar até alinhar com a altura de outro bloco sem precisar saber a medida).
- **Setas Direcionais (toggle por toque, toque repetido destrava)**:
  - `→` (Seta Direita): trava no **Eixo X** (Vermelho).
  - `←` (Seta Esquerda): trava no **Eixo Y** (Verde).
  - `↑` (Seta Cima): trava no **Eixo Z** (Azul).
  - `↓` (Seta Baixo): alterna trava **Paralela / Perpendicular** à aresta de referência ou **Normal à Face** sob o cursor (e trava plano em ferramentas como Círculo/Retângulo/Transferidor).

### 5.3 Caixa de Medidas (VCB — Value Control Box)

A **VCB** fica ancorada permanentemente no canto direito da Barra de Status do FreeCAD enquanto o workbench `SketchPrint` estiver ativo, exibindo rótulo dinâmico contextual (`Comprimento`, `Dimensões`, `Distância`, `Raio`, `Lados`, `Ângulo`, `Escala`) e o valor em tempo real durante o arraste.

#### Regras de Interação da VCB
1. **Zero clique para digitar**: qualquer tecla numérica, sinal (`-`), unidade ou modificador (`*`, `/`) pressionado durante ou imediatamente após uma operação vai direto para a VCB sem exigir clique na caixa de texto.
2. **Feedback em tempo real**: enquanto o usuário digita, a VCB destaca o buffer; ao pressionar `Enter` (ou `Return`), o comando executa imediatamente com o valor exato.
3. **Ajuste Pós-Operação (*Live Post-Commit Adjust*)**: após confirmar uma operação (ex.: clicou para concluir um `Push/Pull` ou `Linha` ou `Retângulo`), o usuário pode digitar um novo valor (ex.: `42.5` + `Enter`, ou `*5` + `Enter` após `Mover/Copiar`) e a última operação é recalculada atomicamente na mesma transação lógica de `Undo`, sem precisar dar `Ctrl+Z` e refazer. O ajuste pós-operação permanece disponível até que o usuário clique para iniciar uma nova ação, troque de ferramenta ou limpe o estado com `Esc`.
4. **Suporte completo a `FreeCAD.Units`**: respeita a unidade padrão do documento (`mm`, `cm`, `m`, `in`, `ft`), mas aceita unidades explícitas a qualquer momento (ex.: `2.5m`, `12mm`, `3/4"`, `1' 6"`), convertendo internamente para milímetros (unidade base do OpenCASCADE).
5. **Suporte a Locale Decimal**: em sistemas com separador decimal vírgula (ex.: `pt-BR`), valores simples aceitam `,` ou `.` (ex.: `12,5`), e pares de coordenadas 2D usam `;` como separador primário (`100;50` ou `100,5;50,2`), aceitando também `,` quando não há ambiguidade decimal (`100,50` em locale ponto ou `100, 50` com espaço).

#### Gramática Formal Suportada pela VCB

| Padrão | Exemplo | Significado | Ferramentas Aplicáveis |
| :--- | :--- | :--- | :--- |
| `<num>[unidade]` | `25`, `-12.5`, `2.5m`, `3/8"` | Distância escalar ou raio | Linha, Push/Pull, Círculo, Arco, Offset, Mover, Trena |
| `<x><sep><y>` | `100,50` ou `100;50` ou `2m;80cm` | Largura e comprimento 2D | Retângulo, Retângulo Rotacionado |
| `<num>s` | `6s`, `12s`, `48s` | Número de lados | Polígono (e subdivisão opcional de referência) |
| `<num>[°\|deg]` | `45`, `45°`, `-30deg` | Ângulo em graus | Rotacionar, Transferidor, Retângulo Rotacionado |
| `[*\|x]<N>` ou `<N>[*\|x]` | `*5`, `5*`, `5x` | Repetir N cópias adicionais ao passo atual | Mover/Copiar, Rotacionar/Copiar |
| `/<N>` | `/4`, `/6` | Dividir distância/ângulo total em N cópias equidistantes | Mover/Copiar, Rotacionar/Copiar |
| `<fator>` ou `<sx>,<sy>,<sz>` | `2`, `0.5`, `-1`, `1.5;1;2` | Fator de escala ou espelhamento (`-1`) | Escalar |
| `<num>mm` (com unidade em Escalar) | `250mm` | Escala absoluta da dimensão do eixo da alça | Escalar |

---

## 6. Especificação Funcional Detalhada por Ferramenta (`RF-001` a `RF-024`)

### 6.1 Seleção e Navegação Contextual

#### `RF-001` — Selecionar (`Space`)
- **Objetivo**: selecionar faces, arestas, sólidos conectados, Grupos, Componentes ou entidades de construção.
- **Fluxo de Interação**:
  - **1 clique**: seleciona a sub-entidade sob o cursor (Face, Aresta, Guia, Grupo ou Componente).
  - **Duplo clique em face**: seleciona a face + todas as arestas de seu contorno.
  - **Duplo clique em Grupo/Componente**: entra no contexto de edição *in-place*.
  - **Triplo clique em geometria solta**: seleciona toda a malha topologicamente conectada dentro do Contexto Ativo.
  - **Box Selection (arraste na viewport)**:
    - **Esquerda → Direita** (caixa sólida azul): seleciona apenas entidades **100% contidas** na caixa.
    - **Direita → Esquerda** (caixa tracejada verde): seleciona todas as entidades **tocadas/cruzadas** pela caixa.
- **Modificadores**: `Shift` (alterna adição/remoção na seleção), `Ctrl` (apenas adiciona), `Ctrl+Shift` (apenas remove).
- **Critérios de Aceite**:
  - `Space` ativa a ferramenta somente quando o foco está na viewport 3D (na Tree View mantém comportamento padrão de visibilidade).
  - Caixa de seleção esquerda→direita vs. direita→esquerda diferencia inclusão total de cruzamento com precisão visual em Coin3D.

---

### 6.2 Ferramentas de Desenho 2D e em Superfície

#### `RF-002` — Linha (`L`)
- **Objetivo**: desenhar segmentos retos contíguos no espaço 3D ou sobre faces existentes, fechando faces e dividindo superfícies.
- **Fluxo**: Clique 1 (origem com snap) → move cursor (linha preview com cor da inferência) → Clique 2 (ou valor na VCB + `Enter`) → continua cadeia automaticamente a partir do último ponto até fechar um loop, clicar novamente no último ponto ou pressionar `Esc`.
- **VCB**: comprimento escalar (`50`, `1.2m`).
- **Comportamento B-Rep**: se o segmento cruzar uma face plana existente, divide a face (*face split*); se fechar um circuito coplanar de arestas, cria a nova `Part.Face` automaticamente.
- **Critérios de Aceite**:
  - Travas `Shift` e setas (`→`, `←`, `↑`, `↓`) funcionam antes e durante o desenho do segmento.
  - Desenhar uma linha de borda a borda em uma face retangular resulta imediatamente em duas faces independentes selecionáveis por `Space` e extrudáveis por `P`.

#### `RF-003` — Retângulo (`R`)
- **Objetivo**: desenhar retângulos alinhados aos eixos do contexto ou ao plano da face sob o cursor.
- **Fluxo**: Clique 1 (canto 1) → arrasta ou clica canto oposto; orientação do plano detectada automaticamente pela face sob o cursor ou ângulo da câmera (XY, XZ, YZ), podendo ser travada com setas (`↑`=XY, `→`=YZ, `←`=XZ).
- **VCB**: `L,W` / `L;W` (suporta editar só um eixo com `,50` ou `50,`). Ajuste pós-operação aceito.
- **Inferências especiais**: `Square` (quadrado) e `Golden Section` (proporção áurea ~1:1.618).
- **Critérios de Aceite**:
  - Cria 4 arestas e 1 face planar automaticamente (ou recorta/imprime a face hospedeira se desenhado sobre face existente).
  - Digitar `100;45` após o primeiro clique ou imediatamente após o segundo clique ajusta exatamente as dimensões para 100×45 mm.

#### `RF-004` — Retângulo Rotacionado
- **Objetivo**: desenhar retângulos com base e inclinação arbitrárias em qualquer plano 3D.
- **Fluxo**: Clique 1 (canto 1) → Clique 2 ou VCB comprimento/ângulo (define aresta base) → move/gira com transferidor virtual → Clique 3 ou VCB `largura,ângulo`.
- **Critérios de Aceite**: permite criar rampas, telhados inclinados e placas em ângulo arbitrário com face planar fechada e divisão de faces quando coplanar.

#### `RF-005` — Círculo (`C`)
- **Objetivo**: criar círculos analíticos reais (OpenCASCADE `Part.Circle`) sem facetas.
- **Fluxo**: Hover define plano normal (travável com setas ou `Shift` sobre uma face) → Clique 1 (centro) → arrasta raio → Clique 2 ou digita raio na VCB + `Enter`.
- **VCB**: raio (ex.: `15` ou `15mm`). Ajuste pós-operação altera o raio mantendo o centro.
- **Comportamento B-Rep**: gera `Part.Edge(Part.Circle(...))` fechada e `Part.Face` plana analítica; se desenhado dentro de outra face plana, cria contorno circular impresso na face (pronto para furo passante ou ressalto).
- **Critérios de Aceite**:
  - Exportação STEP preserva superfície cilíndrica analítica exata após Push/Pull (sem polígonos facetados).
  - Motor de inferência detecta `Center` e 4 pontos `Quadrant` da borda circular.

#### `RF-006` — Arco 2 Pontos e 3 Pontos (`A`)
- **Objetivo**: criar arcos circulares analíticos (`Part.ArcOfCircle`).
- **Fluxo (Modo padrão — Arco 2 Pontos)**: Clique 1 (início) → Clique 2 (fim) → arrasta flecha/abaulamento (*bulge*) com inferência magenta de tangência nas extremidades → Clique 3 ou VCB (`bulge` ou `raio` com `r`, ex: `25r`). Modo **Arco 3 Pontos** disponível na toolbar/submenu.
- **Comportamento B-Rep**: cria curva analítica exata; quando fecha região com arestas existentes ou outra face, imprime/divide ou fecha a face automaticamente.
- **Critérios de Aceite**:
  - Ao partir tangencialmente de uma aresta existente, exibe inferência `Tangent` (ciano/magenta) e cria transição G1 contínua.

#### `RF-007` — Polígono
- **Objetivo**: desenhar polígonos regulares facetados (ex.: sextavado para porcas, octógonos).
- **Fluxo**: Antes ou depois de clicar o centro, usuário digita `<N>s` na VCB (padrão `6s`) → Clique 1 (centro) → Clique 2 ou VCB raio. `Ctrl` alterna entre raio inscrito (vértice) e circunscrito (apótema/aresta).
- **Critérios de Aceite**:
  - Digitar `6s` seguido de `8` cria hexágono regular exato de raio 8 mm; alterar para `8s` pós-operação regenera imediatamente para octógono.

#### `RF-008` — Offset em Face (`F`)
- **Objetivo**: criar contorno paralelo interno ou externo a uma face plana (ou conjunto de arestas coplanares selecionadas).
- **Fluxo**: Hover/clique em face → move cursor para dentro ou fora (preview Coin3D) → Clique 2 ou VCB distância + `Enter`. **Duplo clique** em outra face repete a última distância de offset usada.
- **Comportamento B-Rep**: usa `Wire.makeOffset2D` com tratamento de interseções (*join=intersection*) para eliminar auto-cruzamentos quando o offset fecha cantos agudos, dividindo a face hospedeira em borda + núcleo.
- **Critérios de Aceite**:
  - Funciona em contornos retangulares, em L, circulares e com ilhas internas sem gerar faces inválidas.
  - Duplo clique aplica exatamente a mesma largura de borda em múltiplas faces sequenciais.

---

### 6.3 Ferramentas de Edição 3D

#### `RF-009` — Push/Pull Interativo (`P`)
- **Objetivo**: extrudar ou cortar qualquer face plana em tempo real diretamente na viewport 3D.
- **Fluxo**:
  1. Hover sobre qualquer face plana do contexto ativo destaca a face.
  2. Clique 1 (ou face pré-selecionada) inicia o arraste na direção da normal da face; **preview Coin3D** mostra o volume atualizado em tempo real e a VCB exibe o deslocamento positivo ou negativo.
  3. Clique 2 (com snap possível contra vértices/arestas/faces de outros objetos!) ou digitação na VCB + `Enter` confirma a operação.
  4. **Duplo clique** em qualquer face repete exatamente o último deslocamento do Push/Pull (com sinal).
- **Regras B-Rep Críticas**:
  - **Adição / Extensão**: move ou extruda a face para fora, fundindo ao sólido de forma limpa (`removeSplitter()` para evitar arestas residuais em faces contínuas).
  - **Subtração / Recuo**: extruda para dentro removendo volume via corte booleano limpo.
  - **Furo Passante Automático**: ao empurrar uma sub-face interna (ou face recortada) até coincidir exatamente (dentro da tolerância) com uma face oposta paralela do mesmo sólido, o motor remove ambas as tampas e abre o furo passante completamente vazado sem deixar "película" coplanar.
  - **Modificador `Ctrl` (Nova Face Inicial)**: mantém a face divisória original (cria uma aresta de separação/degrau interno em vez de apenas estender a parede contígua).
  - **Faces Curvas (v2.0)**: se o cursor passar sobre uma face não-plana (cilíndrica/esférica/NURBS), exibe tooltip informativo `"Push/Pull em faces curvas previsto para v2.1"` e não corrompe a topologia.
- **Critérios de Aceite**:
  - Empurrar um círculo desenhado sobre um cubo até a face oposta abre um furo cilíndrico vazado limpo e válido (`Shape.isValid() == True`, `Shape.isClosed() == True`).
  - Digitar um valor pós-operação altera o comprimento da última extrusão/corte em 1 passo atômico de `Undo`.
  - Árvore de objetos permanece com 1 `SketchPrint::Solid` limpo em vez de nós booleanos empilhados.

#### `RF-010` — Mover / Copiar (`M`)
- **Objetivo**: mover entidades (vértices, arestas, faces, sólidos, Grupos, Componentes) com deformação direta ou translação isolada, além de criação de cópias e arrays lineares.
- **Fluxo**:
  - Seleciona entidade(s) (ou pega diretamente sob o cursor se nada estiver selecionado) → Clique 1 (ponto base) → move com inferência e travas de eixo → Clique 2 ou VCB distância.
  - **`Ctrl` (toggle)**: ativa **Modo Cópia** (ícone `+` junto ao cursor).
  - **Arrays Lineares pós-operação**: após soltar uma cópia com `Ctrl`, digitar `*N` (ou `Nx`) cria N cópias adicionais com o mesmo espaçamento; digitar `/N` cria N cópias distribuídas equidistantemente entre a origem e o destino.
- **Comportamento B-Rep**: mover Grupo/Componente atualiza apenas `Placement` (instantâneo); mover face/aresta dentro de um `SketchPrint::Solid` reconstrói as faces adjacentes mantendo topologia válida (quando plano/geométrico viável) ou move o sub-sólido desconectado.
- **Critérios de Aceite**:
  - `M` + `Ctrl` + mover `200mm` + digitar `/4` + `Enter` resulta em 5 instâncias (original + 4 cópias) espaçadas de `50mm` exatamente.
  - Digitar `*3` logo após altera para 3 cópias a `200mm` (total 4 peças) antes de confirmar outra ferramenta.

#### `RF-011` — Rotacionar / Copiar (`Q`)
- **Objetivo**: rotacionar entidades ou geometria selecionada ao redor de um eixo/plano definido por transferidor visual 3D, com suporte a cópias e arrays radiais.
- **Fluxo**: Hover orienta o transferidor Coin3D à normal da face ou eixo (`Shift` ou setas travam o plano de rotação) → Clique 1 (pivô) → Clique 2 (braço de referência) → arrasta ângulo (com snaps de 15° opcionais e inferência) → Clique 3 ou VCB ângulo.
- **Modificadores e Arrays**: `Ctrl` ativa cópia; `*N` e `/N` na VCB geram arrays polares/radiais pós-operação.
- **Critérios de Aceite**:
  - Arrastar mantendo o mouse clicado no Clique 1 permite alinhar o eixo de rotação ao longo de uma aresta arbitrária 3D (dobradiça/eixo inclinado).
  - `Ctrl` + `30°` + `*11` cria um anel completo de 12 peças espaçadas de 30°.

#### `RF-012` — Escalar (`S`)
- **Objetivo**: redimensionar ou espelhar seleções por meio de uma caixa delimitadora 3D com **26 alças** (8 cantos, 12 meios de aresta, 6 centros de face).
- **Fluxo**: Seleciona entidade(s) → `S` exibe bounding box amarela com 26 alças Coin3D → clica alça → arrasta ou digita fator/medida na VCB.
- **Modificadores**:
  - Alças de canto: escala uniforme por padrão (`Shift` alterna não-uniforme); alças de face/aresta: não-uniforme por padrão (`Shift` alterna uniforme).
  - **`Ctrl`**: escala simetricamente a partir do **centro geométrico** da seleção (em vez da alça oposta).
  - **Espelhamento**: digitar `-1` na VCB espelha perfeitamente a seleção no eixo da alça selecionada.
  - **Medida absoluta**: digitar valor com unidade (ex.: `250mm`) ajusta a dimensão total naquele eixo exatamente para `250mm`.
- **Critérios de Aceite**:
  - Escalar um Componente (`App::Link`) altera apenas a escala daquela instância sem deformar a definição mestre.
  - Escalar `-1` em uma peça assimétrica produz espelho válido sem inverter normais (`Shape.isValid() == True`).

#### `RF-013` — Follow Me (Extrusão por Caminho / Sweep)
- **Objetivo**: extrudar um perfil planar ao longo de um caminho contínuo de arestas (molduras, rodapés, tubos, nervuras, revoluções).
- **Fluxo**:
  - **Modo Pré-seleção (recomendado)**: usuário seleciona o caminho contínuo de arestas (ou uma face inteira cujo contorno será o caminho) → ativa `Follow Me` → clica no perfil planar a ser varrido.
  - **Modo Interativo**: ativa `Follow Me` → clica no perfil → arrasta o mouse seguindo arestas conectadas na viewport.
- **Comportamento B-Rep**: utiliza `BRepOffsetAPI_MakePipeShell` com modo `CorrectedFrenet` / `RightCorner` (esquadria automática nos cantos), fechando tampa inicial/final quando caminho aberto ou gerando sólido toroidal contínuo quando caminho fechado.
- **Critérios de Aceite**:
  - Perfil retangular varrido ao redor do perímetro de uma face de piso gera rodapé contínuo com cantos em 45° sem auto-interseção.
  - Perfil semicircular varrido ao redor de uma circunferência gera esfera/toroide sólido válido.

#### `RF-014` — Borracha (`E`)
- **Objetivo**: apagar arestas e entidades de construção com clique ou arraste contínuo (*sweep*), preservando ou curando faces adjacentes.
- **Fluxo**: Clique ou mantenha o botão esquerdo pressionado passando sobre arestas/guias/cotas; itens sob o cursor destacam-se antes da confirmação ao soltar o mouse (`Esc` cancela antes de soltar).
- **Modificadores**:
  - **Padrão**: apaga a aresta; se separava duas faces coplanares idênticas, funde-as em uma única face; se delimitava uma única face externa, remove a face dependente.
  - **`Shift` (Ocultar/Suavizar aresta)**: oculta a visibilidade visual da aresta (*soft/smooth edge* na visualização) sem destruir a topologia B-Rep da face.
- **Critérios de Aceite**:
  - Passar a borracha sobre uma linha divisória no meio de um retângulo restaura a face única original sem deixar vértices órfãos desnecessários.

#### `RF-015` — Chanfro / Fillet Rápido
- **Objetivo**: arredondar (`Fillet`) ou chanfrar (`Chamfer`) arestas e loops de faces diretamente no modelo 3D, essencial para mecânica e impressão 3D.
- **Fluxo**: Seleciona uma ou múltiplas arestas (ou duplo clique para loop tangente) → ativa `Fillet` ou `Chanfro` → arrasta na viewport com preview em tempo real → clique ou digita raio/distância na VCB + `Enter`.
- **Comportamento B-Rep**: aplica `Shape.makeFillet(r, edges)` ou `Shape.makeChamfer(d, edges)` diretamente sobre o `SketchPrint::Solid`, com tratamento seguro caso o raio exceda o limite geométrico da aresta (clamp/aviso não-destrutivo).
- **Critérios de Aceite**:
  - Arredondar as 4 arestas verticais de uma caixa com `5mm` produz sólido fechado estanque com faces cilíndricas tangentes exatas no STEP/STL.

#### `RF-016` — Operações Booleanas entre Grupos / Sólidos
- **Objetivo**: combinar Grupos, Componentes ou Sólidos isolados sem precisar sair do workbench (`União`, `Subtração / Recorte`, `Interseção`, `Trim / Aparar`).
- **Fluxo**: Seleciona Grupo/Sólido A e Grupo/Sólido B → escolhe operação booleana → valida que ambos são sólidos fechados (*manifold*) → gera resultado limpo (com opção de manter ou consumir o sólido ferramenta).
- **Critérios de Aceite**:
  - Se um dos alvos não for um sólido fechado válido, bloqueia com destaque visual das arestas abertas e instrução clara, em vez de falhar silenciosamente.

---

### 6.4 Ferramentas de Construção e Anotação

#### `RF-017` — Trena / Linhas-Guia (`T`)
- **Objetivo**: medir distâncias rápidas entre dois pontos, criar linhas-guia infinitas paralelas ou pontos-guia, e redimensionar a escala do contexto/modelo.
- **Fluxo**:
  - Clique em aresta/vértice e arraste → se **`Ctrl` ativo (modo guia)**: cria `GuideLine` paralela infinita (ao partir de aresta) ou `GuidePoint` + linha tracejada (ao partir de vértice); com `Ctrl` desativado: apenas mede e exibe na VCB/tooltip.
  - **Redimensionamento de Escala**: imediatamente após medir a distância entre dois pontos (ex.: mediu `142mm`), se o usuário digitar um novo valor na VCB (ex.: `200mm`) e confirmar diálogo `"Deseja redimensionar o contexto ativo proporcionalmente?"`, toda a geometria do contexto ativo é escalada pelo fator `200 / 142`.
- **Critérios de Aceite**:
  - Linhas-guia não dividem faces B-Rep, são ignoradas na exportação STL/3MF/STEP e funcionam como alvos de alta precisão para o Motor de Inferência.

#### `RF-018` — Transferidor (*Protractor*)
- **Objetivo**: medir ângulos e criar linhas-guia angulares infinitas para cortes em esquadria, telhados e chanfros.
- **Fluxo**: Alinha transferidor à face/eixo → Clique 1 (vértice do ângulo) → Clique 2 (braço base) → arrasta ou digita ângulo na VCB (`Ctrl` alterna criação de `GuideLine` angular).
- **Critérios de Aceite**: cria `GuideLine` angular com precisão de `0.01°` utilizável como snap por `Linha` e `Retângulo Rotacionado`.

#### `RF-019` — Cotas 3D (*Dimensions*)
- **Objetivo**: inserir cotas lineares (entre 2 pontos ou comprimento de aresta) e radiais/diâmetro (círculos/arcos) diretamente no espaço 3D.
- **Fluxo**: Clique 1 (ponto/aresta inicial) → Clique 2 (ponto final, ou automático ao clicar uma aresta/círculo) → arrasta direção de afastamento da linha de cota → Clique 3 posiciona.
- **Critérios de Aceite**: cotas são renderizadas nitidamente via Coin3D com texto legível independente do zoom e atualizam o valor caso os vértices referenciados sejam movidos no mesmo contexto.

---

### 6.5 Organização, Acabamento e Fabricação

#### `RF-020` — Grupos e Componentes (`G` para Criar Componente)
- **Objetivo**: isolar subconjuntos geométricos e reutilizar instâncias sincronizadas.
- **Comandos**:
  - `Make Group`: encapsula geometria selecionada em `SketchPrint::Group` isolado.
  - `Make Component` (`G`): cria `SketchPrint::ComponentDef` (nome, descrição, eixos locais) e substitui a seleção por uma instância `App::Link`.
  - `Edit Context` / `Exit Context`: duplo clique entra; `Esc` sai.
  - `Explode` (Desassociar): dissolve o Grupo/Componente trazendo sua geometria de volta ao contexto pai com aplicação imediata de *face imprinting*.
  - `Make Unique`: desconecta uma instância selecionada criando nova `ComponentDef` independente.
- **Critérios de Aceite**:
  - Editar a geometria dentro de 1 instância propaga instantaneamente para todas as outras instâncias sem duplicar memória geométrica desnecessária.

#### `RF-021` — Tags / Etiquetas
- **Objetivo**: controlar visibilidade organizacional por categorias funcionais (ex.: `Estrutura`, `Portas`, `Parafusos`, `Guias`) de forma independente da hierarquia geométrica de Grupos/Componentes.
- **Fluxo**: Painel `Tags` lista tags com checkbox de visibilidade, cor da tag e criação/remoção; selecionar Grupos/Componentes/Guias e atribuir Tag via Entity Info ou painel.
- **Critérios de Aceite**: ocultar uma Tag oculta instantaneamente na viewport todos os objetos associados mantendo integridade topológica e exportando apenas objetos visíveis (opção configurável no exportador).

#### `RF-022` — Balde de Tinta / Materiais (`B`)
- **Objetivo**: aplicar cores e presets visuais de material em faces individuais ou em Grupos/Componentes inteiros.
- **Fluxo**: Seleciona cor/material no Painel de Materiais → clique em face aplica apenas àquela face (atualizando `DiffuseColor` por índice de face); clique em Grupo/Componente aplica às faces não pintadas internamente; **`Alt` + clique** funciona como conta-gotas (*Eyedropper*) capturando o material da face clicada.
- **Critérios de Aceite**:
  - Cores por face sobrevivem a operações de `Push/Pull` e subdivisão de faces (novas faces herdando o material da face-mãe).
  - Exportação `3MF` preserva cores atribuídas quando o formato/fatiador suportar multi-cor.

#### `RF-023` — Ponte de Fabricação: Export to Slicer + 3MF / STL / STEP + Validador *Manifold*
- **Objetivo**: evoluir o [`PrintExport.py`](../PrintExport.py) da v1.0 para uma suíte de fabricação confiável, multiplataforma e configurável.
- **Capacidades**:
  1. **Validador *Manifold* Pré-Exportação**: verifica antes de gerar malha se os objetos selecionados (ou visíveis no documento) são sólidos fechados estanques (`isClosed()`, `isValid()`, orientação consistente de normais, ausência de arestas nuas ou conchas desconexas). Caso haja problemas, destaca visualmente em vermelho/laranja as arestas não-manifold na viewport e exibe relatório objetivo.
  2. **Exportação Multi-Formato**:
     - **3MF** (recomendado para impressão 3D moderna: preserva unidades em mm, múltiplos corpos/peças e cores).
     - **STL Binário** (controle configurável de deflexão linear/angular na tesselação para curvas suaves sem peso excessivo).
     - **STEP (`.stp`/`.step`)** (preserva curvas B-Rep analíticas exatas para CNC, usinagem e CAD mecânico).
  3. **Export to Slicer (One-Click)**:
     - Perfis configuráveis nas Preferências para **PrusaSlicer**, **OrcaSlicer**, **Bambu Studio**, **UltiMaker Cura** ou executável customizado.
     - Detecção automática multiplataforma: Linux (`PATH`, Flatpak/AppImage), macOS (`/Applications/*.app`), Windows (`Program Files`, Registry/PATH).
     - Invocação assíncrona via `subprocess.Popen` sem travar o FreeCAD.
- **Critérios de Aceite**:
  - Um clique no botão `Export to Slicer` envia a peça selecionada (ou modelo visível se nada selecionado) para o fatiador configurado em < 2 segundos para peças típicas.
  - Um objeto com face aberta proposital dispara alerta visual destacando exatamente as arestas abertas antes do envio ao fatiador.

#### `RF-024` — Bridge `QuickSketch` (Compatibilidade `v1.0.0`)
- **Objetivo**: manter ponte opcional com o `Sketcher` nativo do FreeCAD para usuários que desejam restrições paramétricas avançadas (tangência algébrica, equações) sobre uma face do SketchPrint.
- **Fluxo**: Selecionar face plana → acionar `QuickSketch` → cria `Sketcher::SketchObject` ancorado (`FlatFace`) e abre editor do Sketcher; ao fechar o Sketch, opção de converter seu contorno fechado diretamente em `face imprinted` no contexto do SketchPrint.
- **Critérios de Aceite**: preserva compatibilidade funcional com o fluxo de [`QuickDraw.py`](../QuickDraw.py) sem bloquear a experiência direta da v2.0.

---

## 7. UX, Interface do Workbench, Atalhos e Navegação

### 7.1 Organização Visual do Workbench

O Workbench `SketchPrint` organiza os comandos em **5 Toolbars** (também acessíveis no menu `SketchPrint`):
1. **SketchPrint — Seleção & Organização**: `Selecionar (Space)`, `Criar Grupo`, `Criar Componente (G)`, `Borracha (E)`.
2. **SketchPrint — Desenho**: `Linha (L)`, `Retângulo (R)`, `Retângulo Rotacionado`, `Círculo (C)`, `Arco (A)`, `Polígono`, `Offset (F)`.
3. **SketchPrint — Edição 3D**: `Push/Pull (P)`, `Mover/Copiar (M)`, `Rotacionar/Copiar (Q)`, `Escalar (S)`, `Follow Me`, `Chanfro/Fillet`, `Booleanas (Unir/Cortar/Interseção)`.
4. **SketchPrint — Construção & Acabamento**: `Trena (T)`, `Transferidor`, `Cotas 3D`, `Balde de Tinta (B)`.
5. **SketchPrint — Fabricação & Bridge**: `Export to Slicer (One-Click)`, `Exportar (3MF / STL / STEP)`, `Verificar Sólido (Manifold)`, `QuickSketch (Bridge)`.

#### Painéis Acopláveis (Dock Widgets) e Barra de Status
- **Entity Info**: exibe tipo da seleção atual (Face/Área, Aresta/Comprimento, Sólido/Volume, Grupo/Componente), Tag associada, Material e opção rápida de editar lados/nome.
- **Tags**: gerenciamento de camadas de visibilidade.
- **Materiais**: paleta rápida (impressão 3D PLA/PETG, madeiras marcenaria, concreto/vidro arquitetura, metais mecânica + seletor RGB customizado).
- **Barra de Status Inferior**:
  - Esquerda: dica contextual dinâmica da ferramenta ativa (ex.: `"Push/Pull: clique em uma face plana, arraste ou digite distância. Ctrl = nova face | Duplo clique = repetir"`).
  - Direita: **VCB** (`[ Distância:    25.0 mm ]`).

### 7.2 Mapa de Atalhos e Isolamento de Eventos

Para evitar conflitos com atalhos globais do FreeCAD (como `Space` na Tree View para alternar visibilidade, ou `Ctrl+Z`/`Ctrl+C`), todos os atalhos de **1 tecla** do SketchPrint são interceptados por um `QEventFilter` instalado **exclusivamente no widget da viewport 3D (`MDIView` / `View3DInventorViewer`)** quando o workbench `SketchPrint` está ativo:

| Tecla | Ferramenta / Ação | Observação de Escopo |
| :---: | :--- | :--- |
| `Space` | Selecionar (`RF-001`) | Apenas quando foco está na Viewport 3D (Tree View continua alternando visibilidade) |
| `L` | Linha (`RF-002`) | Viewport 3D |
| `R` | Retângulo (`RF-003`) | Viewport 3D |
| `C` | Círculo (`RF-005`) | Viewport 3D |
| `A` | Arco 2 Pontos (`RF-006`) | Viewport 3D |
| `F` | Offset em Face (`RF-008`) | Viewport 3D |
| `P` | Push/Pull (`RF-009`) | Viewport 3D |
| `M` | Mover / Copiar (`RF-010`) | Viewport 3D |
| `Q` | Rotacionar / Copiar (`RF-011`) | Viewport 3D |
| `S` | Escalar (`RF-012`) | Viewport 3D |
| `E` | Borracha (`RF-014`) | Viewport 3D |
| `T` | Trena / Guias (`RF-017`) | Viewport 3D |
| `B` | Balde de Tinta / Materiais (`RF-022`) | Viewport 3D |
| `G` | Criar Componente (`RF-020`) | Quando há seleção ativa |
| `Shift` | Trava inferência / direção / plano | Durante operação ativa |
| `→` / `←` / `↑` / `↓` | Trava Eixo X / Y / Z / Normal-Paralelo | Toggle durante operação |
| `Ctrl` (`Cmd` no macOS) | Cópia (`M`/`Q`), Nova Face (`P`), Guia (`T`/`Protractor`), Centro (`S`) | Toggle contextual |
| `Esc` | Cancela etapa atual da ferramenta ou sai do Contexto Ativo | Sequencial e seguro |
| `Enter` / `Return` | Confirma entrada numérica da VCB | Inclusive ajuste pós-operação |

*(Nota: no macOS, o modificador secundário contextual descrito como `Ctrl` aceita `Option/Alt` ou `Ctrl` conforme convenção ergonômica do FreeCAD para não colidir com `Cmd` de sistema ou clique direito com `Ctrl+Click`, configurável nas Preferências).*

### 7.3 Navegação de Câmera

- **Padrão**: o `SketchPrint` respeita integralmente o estilo de navegação escolhido pelo usuário no FreeCAD (`CAD`, `Blender`, `Gesture`, `Revit`, `TinkerCAD`, etc.).
- **Preset Opcional "SketchUp Navigation"**: disponibilizado nas Preferências do SketchPrint (e toggle rápido opcional):
  - Botão do meio pressionado + arraste = **Órbita** (ao redor do ponto sob o cursor).
  - `Shift` + Botão do meio + arraste = **Pan**.
  - Roda do mouse = **Zoom focado no cursor**.
  - `Zoom Extents` (`Shift+Z`) = enquadra todo o modelo ou seleção.

---

## 8. Arquitetura Técnica no FreeCAD 1.0+

### 8.1 Visão em Camadas

```mermaid
flowchart TD
    UI["Camada UI / PySide6 (Toolbars, Painéis, VCB Status Bar)"] --> SM["Máquina de Estados & Dispatcher de Ferramentas (InteractiveTool)"]
    SM --> INF["Motor de Inferência & Raycast (SnapEngine + SpatialIndex)"]
    SM --> VIEW["Camada Coin3D / Pivy (Overlay Separator, Gizmos, Previews)"]
    SM --> TX["Gerenciador de Transações FreeCAD (Undo/Redo + Post-Adjust)"]
    INF --> VIEW
    TX --> BREP["Motor Geométrico Direto B-Rep (OpenCASCADE / Part)"]
    BREP --> DOC["Modelo de Documento (FeaturePython, Group, App::Link, Tags)"]
    DOC --> EXP["Ponte de Fabricação (Manifold Validator, 3MF/STL/STEP, Slicers)"]
```

### 8.2 Ciclo de Vida de uma Ferramenta Interativa

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> PickOrigin: "Ativar Ferramenta / Hover com Snap"
    PickOrigin --> DraggingPreview: "Clique 1 (Abre Transação / Preview Coin3D)"
    DraggingPreview --> DraggingPreview: "MouseMove (Atualiza Inferência + VCB + Ghost)"
    DraggingPreview --> CommittedPostAdjust: "Clique 2 ou VCB Enter (Executa B-Rep + Commit)"
    DraggingPreview --> Idle: "Esc (Aborta Transação + Limpa Overlay)"
    CommittedPostAdjust --> CommittedPostAdjust: "Nova entrada VCB + Enter (Re-executa na última ação)"
    CommittedPostAdjust --> PickOrigin: "Novo clique ou ação de desenho"
    CommittedPostAdjust --> Idle: "Troca de ferramenta ou Esc"
```

### 8.3 Sequência do `Push/Pull` Direto com Furo Passante

```mermaid
sequenceDiagram
    participant U as Usuário (Viewport)
    participant T as PushPullTool
    participant V as Coin3DOverlay
    participant B as BRepEngine (OCCT)
    participant D as FreeCAD Document

    U->>T: Hover sobre Face plana
    T->>B: Verifica is_planar_face() e normal
    T->>V: Destaca sub-face sob cursor
    U->>T: Clique 1 + arraste (ou digita VCB)
    T->>V: Atualiza prisma fantasma + VCB ao vivo
    U->>T: Clique 2 / Enter (distância d)
    T->>D: openTransaction("SketchPrint PushPull")
    T->>B: execute_push_pull(solid, face_ref, d, create_new_face)
    alt d < 0 e atinge face paralela oposta
        B->>B: Micro-extensão de corte + Cut + removeSplitter()
    else d > 0 (Adição)
        B->>B: Extrude normal + Fuse + removeSplitter()
    end
    B-->>T: Nova Shape B-Rep válida + mapeamento de materiais
    T->>D: Atualiza FeaturePython.Shape + recompute() + commitTransaction()
    T->>V: Limpa preview e entra em estado PostAdjust
```

### 8.4 Estrutura Modular Proposta de Diretórios

A evolução da v1.0 (`QuickDraw.py`, `PushPull.py`, `PrintExport.py`) para a v2.0 reorganizará o repositório em um pacote Python limpo e testável de forma desacoplada da GUI:

```text
SketchPrint/
├── .github/
│   ├── ISSUE_TEMPLATE/              # Templates de bug report e feature request
│   ├── PULL_REQUEST_TEMPLATE.md     # Checklist de revisão de PR
│   └── workflows/
│       ├── ci.yml                   # CI multi-OS (Linux/macOS/Windows) e conformidade
│       └── release.yml              # Automação de GitHub Release por tag semver
├── Init.py                          # Shim de inicialização modo console / headless
├── InitGui.py                       # Shim GUI delegando ao pacote freecad.sketchprint
├── package.xml                      # Manifesto Addon Manager Format 1 (FreeCAD 1.0+)
├── pyproject.toml                   # Empacotamento Python PEP 517/621
├── CHANGELOG.md                     # Histórico de releases (Keep a Changelog)
├── ARCHITECTURE.md                  # Documentação de arquitetura e módulos
├── CONTRIBUTING.md                  # Guia de colaboração e testes headless
├── README.md                        # Documentação principal do Workbench
├── freecad/
│   └── sketchprint/                 # Namespace package PEP 420 (Workbench Starter Kit)
│       ├── __init__.py              # Entry-point não-gráfico do pacote namespaced
│       └── init_gui.py              # Definição oficial do SketchPrintWorkbench
├── docs/
│   ├── PRD.md                       # Este documento
│   └── future_steps.md              # Roadmap de evolução pós-v2.0
├── Resources/
│   ├── icons/                       # Ícones SVG padronizados (64x64 viewBox)
│   ├── ui/                          # Estilos / assets Qt se necessários
│   └── translations/                # Arquivos .ts / .qm (pt_BR, en_US)
├── sketchprint/
│   ├── __init__.py
│   ├── core/
│   │   ├── preferences.py           # FreeCAD.ParamGet wrapper
│   │   ├── transactions.py          # Atomic Undo/Redo + PostAdjust controller
│   │   ├── vcb_parser.py            # Parser formal da VCB + FreeCAD.Units
│   │   ├── units_helper.py          # Conversão e formatação locale-aware
│   │   └── shortcut_filter.py       # QEventFilter isolado na Viewport 3D
│   ├── geometry/
│   │   ├── tolerances.py            # Constantes geométricas (1e-5, 1e-4 mm)
│   │   ├── face_utils.py            # Coplanaridade, normal, busca de face oposta
│   │   ├── imprinting.py            # Face splitting (BOPAlgo / generalFuse) + auto-loop
│   │   ├── push_pull_ops.py         # Lógica Push/Pull (Fuse, Cut, Through-Hole, Ctrl)
│   │   ├── healing.py               # Borracha: remoção de arestas + fusão coplanar
│   │   ├── direct_transforms.py     # Move/Rotate/Scale de faces/arestas e arrays
│   │   ├── sweep_fillet.py          # Follow Me (MakePipeShell), Offset2D, Fillet/Chamfer
│   │   ├── booleans.py              # Operações booleanas entre Grupos/Sólidos
│   │   └── manifold_check.py        # Validador estanque e detecção de arestas nuas
│   ├── objects/
│   │   ├── solid_proxy.py           # FeaturePython SketchPrint::Solid + FaceMaterials
│   │   ├── group_proxy.py           # SketchPrint::Group container isolado
│   │   ├── component_proxy.py       # ComponentDef + instâncias App::Link
│   │   ├── context_manager.py       # ContextStack e edição in-place
│   │   ├── guide_proxy.py           # GuideLine, GuidePoint, Dimension3D
│   │   └── tag_manager.py           # Gerenciador de Tags/Etiquetas
│   ├── inference/
│   │   ├── snap_types.py            # Enum, prioridades, cores, tooltips
│   │   ├── spatial_index.py         # Cache/índice espacial de vértices/arestas
│   │   ├── raycaster.py             # Picking B-Rep + projeção no plano de trabalho
│   │   └── snap_engine.py           # Motor de inferência + From-Point + travas
│   ├── viewport/
│   │   ├── overlay_manager.py       # SoSeparator dedicado + teardown garantido
│   │   ├── markers.py               # Marcadores screen-space e linhas de inferência
│   │   ├── preview_mesh.py          # Ghost geometry e bounding box de 26 alças
│   │   └── navigation_preset.py     # Preset opcional SketchUp Navigation
│   ├── tools/
│   │   ├── base_tool.py             # Classe base InteractiveTool (state machine)
│   │   ├── select_tool.py           # RF-001
│   │   ├── line_tool.py             # RF-002
│   │   ├── rect_tools.py            # RF-003, RF-004
│   │   ├── curve_tools.py           # RF-005, RF-006, RF-007
│   │   ├── offset_tool.py           # RF-008
│   │   ├── push_pull_tool.py        # RF-009
│   │   ├── transform_tools.py       # RF-010, RF-011, RF-012
│   │   ├── follow_me_tool.py        # RF-013
│   │   ├── eraser_tool.py           # RF-014
│   │   ├── fillet_tool.py           # RF-015
│   │   ├── measure_tools.py         # RF-017, RF-018, RF-019
│   │   ├── paint_tool.py            # RF-022
│   │   └── quick_sketch_bridge.py   # RF-024 (compatibilidade v1.0)
│   ├── ui/
│   │   ├── vcb_widget.py            # Caixa de Medidas na Status Bar
│   │   ├── entity_info_panel.py     # Dock Entity Info
│   │   ├── tags_panel.py            # Dock Tags
│   │   ├── materials_panel.py       # Dock Materiais
│   │   └── preferences_page.py      # Página de preferências do FreeCAD
│   └── export/
│       ├── slicer_registry.py       # Descoberta multiplataforma de fatiadores
│       └── exporter.py              # Exportação 3MF/STL/STEP + invocação Slicer
└── tests/
    ├── test_vcb_parser.py           # Testes headless Python puro
    ├── test_brep_imprinting.py      # Testes headless FreeCADCmd
    ├── test_push_pull.py            # Testes headless FreeCADCmd
    ├── test_transforms_booleans.py  # Testes headless FreeCADCmd
    ├── test_components_tags.py      # Testes headless FreeCADCmd
    └── test_export_manifold.py      # Testes headless FreeCADCmd
```

### 8.5 Estratégia OpenCASCADE (B-Rep) para Desempenho e Estabilidade

1. **Imprinting / Face Splitting (`imprinting.py`)**:
   - Coleta todas as arestas novas desenhadas dentro de uma face plana alvo; valida interseções e aplica `BOPAlgo_Splitter` (via API `Part.Shape.generalFuse` / `split` do FreeCAD) apenas sobre o subconjunto local das faces atingidas quando possível, evitando reprocessar o sólido inteiro desnecessariamente.
   - Em seguida, agrupa arestas soltas coplanares com `Part.sortEdges()` para reconstruir `Part.Wire` fechados e gerar novas `Part.Face`.
2. **Limpeza Topológica Controlada**:
   - Usa `shape.removeSplitter()` após `Fuse` / `Cut` / `Borracha` somente nas regiões afetadas para eliminar linhas residuais coplanares, preservando intencionalmente arestas de contorno que delimitam materiais diferentes no `FaceMaterials`.
3. **Preservação de Cores por Face**:
   - Ao dividir ou extrudar uma face que possui material atribuído, o mapeamento de `FaceMaterials` propaga a cor/material da face original para as sub-faces resultantes usando correspondência geométrica (normal + centroide/containment), evitando perda de pintura durante a modelagem.
4. **Higiene do Scenegraph Coin3D (`overlay_manager.py`)**:
   - Todo gráfico temporário vive em um único `SoSeparator` montado no `root` da cena ativa e removido em bloco `try ... finally` ao sair da ferramenta, garantindo zero nós órfãos mesmo após exceções.
5. **Preferências e Persistência**:
   - Todas as configurações são armazenadas em `FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Mod/SketchPrint")`.

---

## 9. Requisitos Não-Funcionais (`RNF-001` a `RNF-010`)

| ID | Categoria | Requisito Objetivo |
| :--- | :--- | :--- |
| `RNF-001` | **Performance Interativa** | Inferência + preview Coin3D devem operar a ≥ 30 FPS em cenas com até 500 faces e ≥ 60 FPS em cenas ≤ 100 faces, utilizando cache espacial reconstruído apenas após commit geométrico. |
| `RNF-002` | **Tolerâncias Geométricas** | Tolerância padrão de coincidência de vértices `1e-4 mm` e tolerância de coplanaridade/ortogonalidade `1e-5`; nenhuma operação deve introduzir tolerâncias frouxas (`> 1e-2 mm`) no `.Shape` salvo. |
| `RNF-003` | **Portabilidade Multiplataforma** | Código 100% compatível com Linux, macOS e Windows sem caminhos hardcoded (sem `/tmp` fixo fora de `tempfile`, usando `os.path.join` / `pathlib` e `QStandardPaths`). |
| `RNF-004` | **Compatibilidade FreeCAD / Qt** | Compatível com FreeCAD **1.0+** e **1.1+**, Python **3.10+**, usando exclusivamente **PySide6** (removendo fallbacks legados de `PySide`/`PySide2` onde incompatíveis, mantendo shim limpo se necessário para 1.0). |
| `RNF-005` | **Resiliência e Recuperação** | Falhas do OpenCASCADE (`Part.OCCError`, booleanas inválidas) devem abortar apenas a operação corrente via `abortTransaction()`, exibir mensagem clara no Console/Toast e nunca travar a GUI do FreeCAD. |
| `RNF-006` | **Atomicidade de Undo/Redo** | Toda operação confirmada (inclusive ajustes pós-operação via VCB) deve gerar um único estado consistente de `Undo` via `doc.openTransaction` / `commitTransaction`. |
| `RNF-007` | **Portabilidade de Arquivo `.FCStd`** | Documentos salvos pelo SketchPrint devem abrir visualmente e manter seu `.Shape` B-Rep legível em qualquer FreeCAD sem o addon instalado (fallback padrão de `Part::FeaturePython`). |
| `RNF-008` | **Internacionalização (i18n)** | Strings visíveis na UI devem usar `QT_TRANSLATE_NOOP` / `translate`, com suporte inicial completo a `pt_BR` e `en_US`. |
| `RNF-009` | **Qualidade de Exportação** | Exportações `3MF`/`STL` devem permitir controle explícito de deflexão linear (`0.01–0.1 mm`) e angular (`5°–15°`); exportações `STEP` devem preservar superfícies analíticas sem tesselação. |
| `RNF-010` | **Testabilidade Headless** | Toda a lógica de `sketchprint/geometry/`, `sketchprint/core/vcb_parser.py` e `sketchprint/export/` deve ser importável e testável via `FreeCADCmd` sem dependência de servidor gráfico X11/Wayland/GUI. |

---

## 10. Casos de Borda, Riscos Técnicos e Mitigações

| Risco / Caso de Borda | Impacto | Estratégia de Mitigação |
| :--- | :---: | :--- |
| **Falhas de coplanaridade no corte booleano (`Part::Cut`)** ao furar até face oposta | Alto | Para furo passante, detectar a face paralela oposta por projeção de raio e estender o prisma de corte por `0.05 mm` além da face de entrada e da face de saída antes de executar o `Cut` (estratégia *through-cut oversize*), garantindo corte limpo sem película residual. |
| **Degeneração / *slivers* no *Face Splitting*** quando arestas quase tocam bordas existentes | Alto | Aplicar *vertex snapping* prévio (`1e-4 mm`) sobre as arestas de fronteira antes de invocar `generalFuse`/`Splitter` e validar área mínima de faces resultantes (`> 1e-6 mm²`). |
| **Lentidão no Motor de Inferência em montagens com milhares de faces** | Médio/Alto | Indexar vértices e bounding boxes de arestas por objeto em grade espacial (`spatial_index.py`) e filtrar primeiro por proximidade de raio na tela (*screen-space picking*) usando Coin3D `SoRayPickAction` antes de consultar distância exata B-Rep. |
| **Conflito da tecla `Space` e atalhos de 1 tecla com a UI do FreeCAD** | Médio | Instalar `QEventFilter` apenas no widget da viewport 3D (`GraphicsView`); ignorar quando modais, `QLineEdit` (exceto captura controlada da VCB) ou Tree View estiverem com foco ativo. |
| **Deformação topológica inválida ao usar Mover (`M`) em uma única aresta compartilhada por faces não-coplanares** | Médio | Verificar se os planos das faces adjacentes permanecem válidos após translação do vértice/aresta; quando a transformação quebrar planaridade de uma face de 4+ vértices, triangular/dividir automaticamente pela diagonal (com aviso) ou restringir ao eixo válido, validando `Shape.isValid()` antes do commit. |
| **Tentativa de Push/Pull em face curva (cilíndrica/toroidal/NURBS) na v2.0** | Baixo/Médio | Bloqueio explícito antes do preview com feedback visual na barra de status e tooltip indicando previsão para `v2.1`, evitando comportamento inesperado. |
| **Abertura de `.FCStd` sem o addon SketchPrint instalado** | Baixo | Armazenar a geometria final sempre em `.Shape` padrão de `Part::FeaturePython` e usar `App::Link` nativo para instâncias de Componentes, permitindo visualização e exportação mesmo sem o workbench instalado. |

---

## 11. Estratégia de Testes e Verificação

### 11.1 Testes Automatizados Headless (`FreeCADCmd`)

Todos os módulos de núcleo, geometria, organização e exportação terão suíte automatizada executável via `FreeCADCmd -c` (ou `pytest` / `unittest` carregado no ambiente Python do FreeCAD):

1. **`test_vcb_parser.py`**: escalares negativos/positivos, unidades mistas (`2.5m`, `3/4"`, `12mm`), pares `100,50` e `100;50`, arrays `*5`, `5x`, `/4`, polígonos `6s`, ângulos `45°`, escala `-1` e validação de erros em entradas inválidas.
2. **`test_brep_imprinting.py`**: auto-fechamento de retângulo/linha/círculo em face plana, divisão de 1 face em 2/4 sub-faces, offset com cantos agudos, preservação de curvas analíticas (`Part.Circle`, `Part.ArcOfCircle`).
3. **`test_push_pull.py`**: Push positivo (`Fuse`), Push negativo (`Cut`), furo passante automático em bloco retangular e em peça com múltiplas espessuras, modificador `Ctrl` (manter face inicial), rejeição segura de face cilíndrica, cura de faces com Borracha (`healing.py`).
4. **`test_transforms_booleans.py`**: Move/Copy com `*N` e `/N`, Rotate com eixo arbitrário, Scale `-1` (espelho válido), Follow Me em caminho quadrado com cantos em esquadria e em círculo (esfera/toroide), Chanfro/Fillet rápido, Booleanas entre Grupos.
5. **`test_components_tags.py`**: criação de Grupo isolado (sem *sticky* externo), criação de Componente e múltiplas instâncias `App::Link`, edição na `ComponentDef` refletida nas instâncias, `Make Unique`, `Explode` com imprinting, visibilidade por `Tags`.
6. **`test_export_manifold.py`**: detecção positiva de sólido válido, detecção negativa de shell aberto destacando arestas nuas, geração real e não-vazia de arquivos `STL`, `3MF` e `STEP` válidos no `tempfile.TemporaryDirectory()`.

### 11.2 Testes de Integração GUI / Coin3D e Aceitação por Persona

- **Smoke Tests GUI**: abertura do workbench `SketchPrint`, ativação/desativação limpa de todas as ferramentas verificando que `overlay_manager.py` zera os nós temporários no scenegraph ao sair, disparo dos atalhos na viewport sem bloquear `Space` na Tree View.
- **Matriz de Aceitação Manual (Linux / macOS / Windows)**:
  - Executar as 4 jornadas completas descritas na **Seção 2** (Case 3D para OrcaSlicer, Estante modular com Componentes e `/4`, Planta baixa com aberturas passantes e Follow Me, Suporte mecânico exportado em STEP) validando usabilidade, clareza da VCB e estabilidade de Undo/Redo.

### 11.3 CI/CD & Automação de Releases (GitHub Actions)

- **Workflow de Integração Contínua ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml))**:
  - Executado em todo `push` e `pull_request` para a branch `main`, em matriz multi-SO (`ubuntu-latest`, `macos-latest`, `windows-latest`, Python `3.10`/`3.11`/`3.12`), rodando a suíte Python pura (`test_vcb_parser`, inferência, roteamento de atalhos, descoberta de slicers, navegação, i18n, isolamento `RNF-010` e conformidade `package.xml`/`pyproject.toml`/PEP 420).
- **Workflow de Publicação de Release ([`.github/workflows/release.yml`](../.github/workflows/release.yml))**:
  - Disparado automaticamente em duas situações (serializado por `concurrency: release-${{ github.repository }}`):
    1. **Auto-tag em `push` na `main`**: quando arquivos de versão (`package.xml`, `pyproject.toml`, `sketchprint/__init__.py`, `__init__.py`) são atualizados na `main`, o workflow verifica se a tag correspondente já existe (ignorando versões já publicadas como `2.0.0`); para versões novas (`2.0.1`, `2.1.0`, etc.), valida a paridade de versão e os testes, cria a tag anotada, faz `git push origin <tag>` e publica a GitHub Release.
    2. **Push explícito de tag semântica (`X.Y.Z`, `vX.Y.Z`, ou `--follow-tags`) / `workflow_dispatch`**: valida paridade de versão entre tag Git, `package.xml`, `pyproject.toml`, `sketchprint/__init__.py` e `__init__.py`, executa a suíte de testes e conformidade, extrai as notas da seção correspondente em `CHANGELOG.md` e publica/atualiza a GitHub Release via `gh release create` / `gh release edit`.

---

## 12. Roadmap de Implementação por Milestones

### Pré-Desenvolvimento (Concluído)
- Especificação completa de Produto e Arquitetura (`docs/PRD.md`).
- Desdobramento operacional em Rules, Skills e Subagentes especializados (`AGENTS.md`, `.agents/`).
- Tracking de evolução publicado no `README.md`.

### Milestones da `v2.0.0`

| Milestone | Escopo Principal | Requisitos Cobertos | Critério de Saída |
| :--- | :--- | :--- | :--- |
| **M1 — Fundação, VCB & Motor de Inferência** | Pacote `sketchprint/`, `InteractiveTool`, `overlay_manager`, `SnapEngine` completo, `VCB` + `FreeCAD.Units` + Post-Adjust, `shortcut_filter`, suíte headless base | `RF-001` (parcial), `RNF-001`..`006`, `RNF-010` | Snaps coloridos, travas `Shift`/setas e VCB funcionando com 30+ FPS e testes de parser 100% verdes. |
| **M2 — Motor B-Rep Direto & Ferramentas de Desenho** | `SketchPrint::Solid`, auto-loop, face imprinting/splitting, `Selecionar`, `Linha`, `Retângulo`, `Retângulo Rotacionado`, `Círculo` e `Arco` analíticos, `Polígono`, `Offset` | `RF-001`..`RF-008` | Desenho direto em faces dividindo regiões e preservando curvas analíticas sem facetas. |
| **M3 — Push/Pull Interativo & Edição Core** | `Push/Pull` 3D ao vivo (adição, corte, furo passante automático, duplo clique, `Ctrl`, guarda de face curva), `Borracha` (cura coplanar + `Shift`), `Mover/Copiar` (`*N`, `/N`) | `RF-009`, `RF-010`, `RF-014` | Fluxo completo de modelagem direta funcional com árvore limpa e Undo atômico. |
| **M4 — Transformações Avançadas, Follow Me, Fillet & Booleanas** | `Rotacionar/Copiar` (arrays radiais), `Escalar` (26 alças + `-1` espelho), `Follow Me`, `Chanfro/Fillet rápido`, `Booleanas` entre Grupos/Sólidos | `RF-011`, `RF-012`, `RF-013`, `RF-015`, `RF-016` | Suporte completo a geometrias complexas para mecânica, marcenaria e arquitetura. |
| **M5 — Grupos, Componentes, Guias, Cotas, Materiais & Tags** | `Group`, `ComponentDef` + `App::Link` + edição *in-place*, `Trena` (+ rescale), `Transferidor`, `Cotas 3D`, `Balde de Tinta/Materiais`, `Tags`, `Entity Info` | `RF-017`..`RF-022` | Montagens multi-peça sincronizadas com organização por tags, cotas e pintura por face. |
| **M6 — Fabricação, Bridge v1.0, Polimento & Release v2.0** | `Export to Slicer` multiplataforma (PrusaSlicer, OrcaSlicer, Bambu Studio, Cura), `3MF`/`STL`/`STEP`, `Validador Manifold`, `QuickSketch` bridge, `SketchUp Navigation` preset, i18n, QA final, `package.xml` `2.0.0` | `RF-023`, `RF-024`, `RNF-003`, `RNF-008`, `RNF-009` | Todas as jornadas da Seção 2 aprovadas em Linux, macOS e Windows; tag `v2.0.0` publicada. |

### Pós-v2.0 (Futuro)
- **v2.1**: Push/Pull radial/normal em faces curvas, desenho projetado em superfícies curvas, exportação `DXF`/`SVG`/CNC e *nesting*.
- **v2.2**: Planos de Corte (*Section Planes*), Cenas/Câmeras salvas e texturização UV avançada.

---

## 13. Glossário SketchUp ↔ FreeCAD / OpenCASCADE

| Conceito no SketchUp | Equivalente Técnico no SketchPrint v2.0 (FreeCAD / OCCT) |
| :--- | :--- |
| **Edge / Face solta (*Sticky Geometry*)** | `Part.Edge` e `Part.Face` coexistem em um único `SketchPrint::Solid` (`Part::FeaturePython`) |
| **Face Splitting (dividir face ao riscar)** | *Face Imprinting* via `BOPAlgo_Splitter` / `generalFuse` + `Part.sortEdges` |
| **Healing (unir faces ao apagar aresta)** | Fusão coplanar de `Part.Face` adjacentes + `removeSplitter()` seletivo |
| **Circle / Arc (24 lados)** | `Part.Circle` / `Part.ArcOfCircle` analíticos reais (ou `Polygon` para `Ns` facetado) |
| **Group** | `SketchPrint::Group` (`App::Part` isolado com seu próprio `SketchPrint::Solid`) |
| **Component & Instances** | `SketchPrint::ComponentDef` + múltiplas instâncias `App::Link` |
| **Edit Group / Component** | `ContextStack` ativa + fade visual do entorno via Coin3D |
| **Tag / Layer** | `TagManager` (atributo de visibilidade desacoplado do container geométrico) |
| **Inferencing Engine** | `SnapEngine` + `SpatialIndex` + `Coin3D Overlay` |
| **VCB (Measurements Box)** | `VCBWidget` na Barra de Status + `vcb_parser.py` com `FreeCAD.Units` |
| **Solid Inspector / Manifold** | `manifold_check.py` (`isClosed()`, `isValid()`, detecção de arestas nuas) |
