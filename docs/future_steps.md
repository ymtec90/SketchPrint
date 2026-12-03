# Próximos Passos e Roadmap Pós-v2.0 — SketchPrint Workbench

> **Referência Base:** [`PRD.md`](PRD.md) (v2.0) | [`PRD_v2.1.md`](PRD_v2.1.md) (Especificação formal da v2.1)  
> **Baseline:** Fechamento do MVP `v2.0.0` (Milestones `M1`–`M6`)

Este documento formaliza o plano de evolução recomendado para o **SketchPrint** após a conclusão do escopo funcional da versão **2.0.0**, priorizando primeiro o amadurecimento prático na GUI, assets visuais e distribuição oficial no FreeCAD, seguido pelas expansões geométricas e de fabricação previstas para as séries **v2.1.0** e **v2.2.0+**.

---

## Contexto e Baseline (`v2.0.0`)

A versão `v2.0.0` estabelece a arquitetura de modelagem direta B-Rep no FreeCAD 1.0+ sobre OpenCASCADE e Coin3D/Pivy, cobrindo:
- Núcleo de ferramentas interativas, Motor de Inferência (`SnapEngine` + `SpatialIndex`), `VCBWidget` (`FreeCAD.Units`) e `PostAdjust`.
- Desenho direto com curvas analíticas (`Part.Circle`, `Part.ArcOfCircle`), *face imprinting/splitting*, `Push/Pull` interativo (com furo passante automático), `Borracha` com cura coplanar e transformações (`Mover`, `Rotacionar`, `Escalar`, `Follow Me`, `Chanfro/Fillet`, `Booleanas`).
- Organização em `SketchPrint::Group`, `ComponentDef` + `App::Link`, edição *in-place* (`ContextStack`), `Trena`, `Transferidor`, `Cotas 3D`, `Tags`, `Materiais` (`PaintBucket`) e `Entity Info`.
- Ponte de fabricação (`Validador Manifold`, exportação `3MF`/`STL`/`STEP`, descoberta multiplataforma de slicers) e bridge `QuickSketch` (`RF-024`).

Antes de adicionar novas frentes geométricas, a prioridade imediata é eliminar lacunas entre a base *headless* validada nos testes automatizados e a experiência de uso real no FreeCAD GUI.

---

## Fase 1 — Estabilização, Assets & Publicação (`v2.0.1` / Pós-Release `v2.0.0`)

Foco em polimento de UX, completude visual, automação de qualidade e distribuição oficial para usuários finais.

### 1.1 Validação Interativa End-to-End em GUI ([PRD §11.2](PRD.md#112-testes-de-integração-gui--coin3d-e-aceitação-por-persona))
- Executar manualmente no FreeCAD 1.0/1.1 em **Linux, macOS e Windows** as 4 jornadas completas da [Seção 2 do PRD](PRD.md#2-personas-casos-de-uso-e-jornadas-end-to-end):
  1. **Maker / Impressão 3D ("Lucas"):** Case eletrônico com `R`, `P`, `F`, furo passante circular, `Fillet` e envio em `3MF` para o **OrcaSlicer**.
  2. **Marceneiro ("Carla"):** Estante modular com `ComponentDef` / `App::Link`, distribuição `/4`, edição *in-place*, `Trena` (`T`), `Cotas 3D` e pintura (`B`).
  3. **Arquiteto ("Rafael"):** Planta baixa volumétrica em metros/centímetros, aberturas passantes, `Grupos` + `Tags` e `Follow Me` perimetral.
  4. **Projetista Mecânico ("Helena"):** Suporte em L com furos analíticos, `*2`, `Chanfro/Fillet`, booleana e exportação `STEP`.
- Medir o *frame rate* real do `SnapEngine` + `OverlayManager` em cenas de 100 a 500 faces (`RNF-001`).
- Validar a ergonomia do `QEventFilter` na viewport (`Space`, `Shift`, setas, `Ctrl`/`Alt` no macOS e captura da VCB) sem conflitos com a *Tree View*, campos de texto ou com o preset opcional *SketchUp Navigation*.

### 1.2 Identidade Visual Completa e Internacionalização (i18n)
- **Ícones SVG (`Resources/icons/`):** Atualmente [`../Resources/icons/`](../Resources/icons/) conta com os 4 ícones herdados da v1.0 (`SketchPrint.svg`, `QuickDraw.svg`, `PushPull.svg`, `PrintExport.svg`). Criar o conjunto completo de ícones SVG padronizados (`64×64` viewBox) para todas as ferramentas das 5 toolbars do Workbench.
- **Traduções compiladas (`.ts` → `.qm`):** Extrair e compilar os catálogos `pt_BR` e `en_US` com `lrelease` em `Resources/translations/`, garantindo que `QT_TRANSLATE_NOOP` e a troca de idioma do FreeCAD reflitam integralmente em menus, toolbars, painéis acopláveis e dicas de status.

### 1.3 CI/CD Headless e Distribuição Oficial
- **GitHub Actions (CI):** Configurar workflow automatizado executando a suíte `tests/` via `FreeCADCmd` a cada *Pull Request* e *push* na branch principal, além de checagem estática garantindo ausência de imports de GUI em módulos *headless* (`RNF-010`).
- **FreeCAD Addon Index:** Validar manifesto `package.xml`, metadados e layout contra o padrão do Addon Manager e submeter o repositório ao índice oficial de addons do FreeCAD para ampliar testes em campo e coleta de feedback real sobre casos de borda B-Rep.

---

## Fase 2 — Evolução Geométrica e Fabricação 2D (`v2.1.0`)

> **Especificação Completa:** Consulte [`docs/PRD_v2.1.md`](PRD_v2.1.md) para o PRD detalhado da versão `2.1.0` (incluindo o *SketchPrint Icon System v2.1* de 50 ícones `64×64`, `ViewportEventBridge`, Superfícies Curvas, `Shell 3D`, BOM, `DXF`/`SVG` e *Nesting 2D*).

Com a `v2.0.x` estável e distribuída, o próximo ciclo de produto deve atacar os dois gargalos de maior valor identificados nas [Seções 3.2](PRD.md#32-fora-do-escopo-na-v200-roadmap-futuro) e [10 do PRD](PRD.md#10-casos-de-borda-riscos-técnicos-e-mitigações).

### Prioridade 1 — `Push/Pull` e Desenho em Superfícies Curvas (*Tools on Surface*)
- **Motivação:** Na v2.0, o `Push/Pull` bloqueia explicitamente faces cilíndricas, toroidais ou NURBS ([PRD §10](PRD.md#10-casos-de-borda-riscos-técnicos-e-mitigações)). Remover essa restrição traz o maior ganho imediato para **Makers 3D** e **Projetistas Mecânicos**.
- **Escopo Técnico:**
  - Extrusão/offset normal e radial controlado sobre faces cilíndricas, cônicas e esféricas via OpenCASCADE (`BRepOffset` / espessamento direcionado com validação *manifold*).
  - Projeção de contornos 2D sobre superfícies curvas (`Part.Face.makeParallelProjection` / curvas geodésicas) permitindo recortes radiais em tubos, rebaixos em carcaças arredondadas e nervuras em peças curvas.

### Prioridade 2 — Exportação 2D Vetorial (`DXF`/`SVG`), Lista de Corte (BOM) e *Nesting*
- **Motivação:** Aproveita diretamente as abstrações já consolidadas no M5 (`SketchPrint::Group`, `ComponentDef` + `App::Link` e `Tags`) para entregar fluxo completo de produção para **Marcenaria** (Persona "Carla"), **Corte Laser** e **Router CNC**.
- **Escopo Técnico:**
  - **Lista de Corte (BOM):** Extração automática de peças/chapas agrupadas por `ComponentDef`, consolidando quantidades de instâncias e dimensões principais (`Comprimento × Largura × Espessura`) com exportação tabular (`CSV`/`Markdown`).
  - **Planificação e Exportação Vetorial:** Rebatimento automático das faces principais para o plano XY com geração limpa de contornos e furações em `DXF` e `SVG` em escala 1:1.
  - **Nesting Básico:** Arranjo automático de peças planas dentro de dimensões configuráveis de chapa/mesa de corte para redução de desperdício.

---

## Fase 3 — Apresentação Arquitetônica e Visualização (`v2.2.0+`)

Expansão orientada principalmente à consolidação da persona de **Arquitetura e Design de Interiores** ("Rafael"), conforme [PRD §3.2](PRD.md#32-fora-do-escopo-na-v200-roadmap-futuro) e [§12](PRD.md#12-roadmap-de-implementação-por-milestones):

- **Planos de Corte (*Section Planes*) Interativos:** Cortes visuais dinâmicos na viewport Coin3D sem alterar a geometria B-Rep subjacente, integrados com ativação rápida e preenchimento de seção.
- **Cenas e Câmeras Salvas:** Persistência de pontos de vista, estado ativo de `Tags` e planos de corte para alternância rápida entre vistas de estudo e apresentação.
- **Texturização UV Avançada:** Aplicação de texturas *raster* (madeiras, tijolos, pedras, acabamentos) com mapeamento UV no Coin3D complementar às cores por face já existentes no `PaintBucket`.

---

## Resumo Executivo de Priorização

| Fase / Release | Foco Principal | Personas Beneficiadas | Critério de Conclusão |
| :--- | :--- | :--- | :--- |
| **v2.0.1 (Curto Prazo)** | QA manual das 4 jornadas em GUI (Linux/macOS/Windows), pacote completo de ícones SVG, `.qm` (`pt_BR`/`en_US`), CI headless e submissão ao Addon Index | Todas | 4 jornadas validadas sem regressões, ícones 100% cobertos, CI verde no GitHub Actions e addon indexado no Addon Manager |
| **v2.1.0 — Prioridade 1** | `Push/Pull` normal/radial em faces curvas e desenho projetado sobre superfícies | Makers 3D, Mecânica | Abertura e extrusão limpa em cilindros/superfícies curvas aprovada no validador *manifold* e exportação `STEP`/`3MF` |
| **v2.1.0 — Prioridade 2** | Lista de Corte (BOM) por `ComponentDef`, planificação XY, exportação `DXF`/`SVG` e *nesting* básico | Marcenaria, Laser/CNC | Geração automatizada de BOM + arquivos `DXF`/`SVG` validados em escala 1:1 |
| **v2.2.0+ (Médio Prazo)** | *Section Planes*, Cenas/Câmeras salvas e texturização UV avançada | Arquitetura & Interiores | Fluxo completo de apresentação arquitetônica preservando integridade do `.FCStd` |
