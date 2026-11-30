# SketchPrint Workbench para FreeCAD 🛠️🖨️

> **Versão Atual (Estável):** `v1.0.0`  
> **Próxima Versão (Em Desenvolvimento):** `v2.0.0` — *Pré-publicação (PRD e Arquitetura de Agentes concluídos)*  
> **Licença:** LGPL-2.1-or-later | **Compatibilidade Alvo v2.0:** FreeCAD 1.0+ (Linux, macOS e Windows)

O **SketchPrint** é um Workbench Open Source para **FreeCAD** que une a fluidez da **modelagem direta estilo SketchUp** (desenho em 2D/3D na viewport, divisão instantânea de faces, Push/Pull interativo e motor de inferência) à precisão das **curvas analíticas B-Rep do OpenCASCADE** e à ponte direta com fatiadores de impressão 3D.

Na série **v2.0**, o SketchPrint amplia seu foco além de **makers e impressão 3D** para atender também **arquitetura, marcenaria e engenharia mecânica rápida**.

---

## 📊 Tracking da Atualização `v1.0.0` → `v2.0.0` (Pré-Publicação)

> [!NOTE]
> Este painel acompanha o progresso oficial antes da publicação da release **`v2.0.0`**. Todas as especificações funcionais, critérios de aceite e decisões técnicas estão documentados em [`docs/PRD.md`](docs/PRD.md).

### Visão Geral de Progresso

| Fase | Descrição | Status | Referência |
| :--- | :--- | :---: | :--- |
| **Fase 0 — Descoberta & PRD** | Entrevista de produto, definição de arquitetura B-Rep direta, inferência, VCB e requisitos `RF-001`..`RF-024` / `RNF-001`..`RNF-010` | ✅ Concluído | [`docs/PRD.md`](docs/PRD.md) |
| **Fase 0.5 — Agentes & Skills** | Desdobramento do PRD em regras (`AGENTS.md`), 6 skills técnicas e plugin de 5 subagentes especialistas Antigravity/Gemini | ✅ Concluído | [`AGENTS.md`](AGENTS.md) |
| **M1 — Fundação & Inferência** | Estrutura `sketchprint/`, `InteractiveTool`, `OverlayManager` Coin3D, `SnapEngine` completo, `VCB` (`FreeCAD.Units` + *Post-Adjust*) e `shortcut_filter` | ⬜ Não iniciado | [Seção 12 (M1)](docs/PRD.md#12-roadmap-de-implementação-por-milestones) |
| **M2 — Desenho Direto B-Rep** | `SketchPrint::Solid`, auto-fechamento de loops, *face imprinting/splitting*, Selecionar, Linha (`L`), Retângulo (`R`), Retângulo Rotacionado, Círculo (`C`) e Arco (`A`) analíticos, Polígono, Offset (`F`) | ⬜ Não iniciado | [Seção 12 (M2)](docs/PRD.md#12-roadmap-de-implementação-por-milestones) |
| **M3 — Push/Pull & Edição Core** | Push/Pull interativo 3D (`P`, arraste ao vivo, furo passante automático, duplo clique, `Ctrl`), Borracha (`E`, cura coplanar + `Shift`), Mover/Copiar (`M` com `*N` e `/N`) | ⬜ Não iniciado | [Seção 12 (M3)](docs/PRD.md#12-roadmap-de-implementação-por-milestones) |
| **M4 — Transformações & Booleanas** | Rotacionar/Copiar (`Q`), Escalar (`S` com 26 alças e espelho `-1`), Follow Me, Chanfro/Fillet rápido, Booleanas entre Grupos/Sólidos | ⬜ Não iniciado | [Seção 12 (M4)](docs/PRD.md#12-roadmap-de-implementação-por-milestones) |
| **M5 — Organização, Guias & Acabamento** | Grupos, Componentes (`App::Link`), edição *in-place*, Trena (`T` + rescale), Transferidor, Cotas 3D, Balde de Tinta (`B`), Tags e Entity Info | ⬜ Não iniciado | [Seção 12 (M5)](docs/PRD.md#12-roadmap-de-implementação-por-milestones) |
| **M6 — Fabricação, QA & Release** | Export to Slicer multiplataforma (PrusaSlicer, OrcaSlicer, Bambu Studio, Cura), `3MF`/`STL`/`STEP`, Validador *Manifold*, `QuickSketch` bridge, preset *SketchUp Navigation*, i18n, `package.xml` `2.0.0` | ⬜ Não iniciado | [Seção 12 (M6)](docs/PRD.md#12-roadmap-de-implementação-por-milestones) |

### O Que Muda da `v1.0.0` para a `v2.0.0`

| Capacidade | `v1.0.0` (Atual na `main`) | `v2.0.0` (Alvo em Construção) |
| :--- | :--- | :--- |
| **Paradigma de Modelagem** | `Sketcher` + `Part::Extrusion` + `Part::Fuse`/`Cut` encadeados | **Modelagem Direta B-Rep** (OpenCASCADE) com árvore enxuta e `Undo/Redo` atômico |
| **Desenho 2D / Superfície** | `QuickDraw` abre o Sketcher em face plana | **Desenho direto na viewport**: Linha, Retângulo, Retângulo Rotacionado, Círculo/Arco analíticos, Polígono, Offset + *face splitting* automático (+ `QuickSketch` bridge) |
| **Push/Pull** | Diálogo modal (`QInputDialog`) sobre Sketch selecionado | **Arraste 3D em tempo real**, preview Coin3D, furo passante automático, duplo clique e `Ctrl` para nova face |
| **Snapping & Medidas** | Sem motor de inferência próprio ou VCB | **Motor de Inferência completo** (Endpoint, Midpoint, On Edge/Face, Paralelo/Perp/Tangente, travas `Shift`/Setas) + **VCB** (`FreeCAD.Units` + ajuste pós-operação) |
| **Organização & Montagem** | Sólidos individuais na árvore | **Contexto Ativo**, **Grupos**, **Componentes (`App::Link`)**, **Tags** e **Materiais por face** |
| **Ferramentas Extras** | Apenas QuickDraw, PushPull, Export | **Mover/Copiar (`*N`, `/N`), Rotacionar, Escalar (26 alças), Follow Me, Borracha, Fillet/Chanfro, Booleanas, Trena, Transferidor, Cotas 3D** |
| **Fabricação & Slicers** | STL temporário em `/tmp` -> `prusa-slicer` | **Validador *Manifold***, exportação **`3MF`/`STL`/`STEP`**, perfis configuráveis (**PrusaSlicer, OrcaSlicer, Bambu Studio, Cura**) em **Linux, macOS e Windows** |

### Checklist Detalhado Pré-Publicação (`v2.0.0`)

- [x] **Pré-Desenvolvimento**: Elaborar PRD completo de Produto e Arquitetura em [`docs/PRD.md`](docs/PRD.md)
- [x] **Pré-Desenvolvimento**: Desdobrar PRD em regras (`AGENTS.md`), 6 skills (`.agents/skills/`) e 5 subagentes (`.agents/plugins/sketchprint-agents/`)
- [ ] **M1**: Estruturar pacote `sketchprint/`, `InteractiveTool`, `OverlayManager`, `SnapEngine`, `VCB` + `shortcut_filter` e testes `test_vcb_parser.py`
- [ ] **M2**: Implementar `SketchPrint::Solid`, *face imprinting/splitting*, auto-loop e ferramentas de desenho (`RF-001`..`RF-008`) + `test_brep_imprinting.py`
- [ ] **M3**: Implementar `Push/Pull` interativo (`RF-009`), `Borracha` com cura coplanar (`RF-014`) e `Mover/Copiar` (`RF-010`) + `test_push_pull.py`
- [ ] **M4**: Implementar `Rotacionar` (`RF-011`), `Escalar` (`RF-012`), `Follow Me` (`RF-013`), `Chanfro/Fillet` (`RF-015`) e `Booleanas` (`RF-016`) + `test_transforms_booleans.py`
- [ ] **M5**: Implementar `Grupos`/`Componentes` (`App::Link`), `Trena`, `Transferidor`, `Cotas 3D`, `Balde de Tinta`, `Tags` e `Entity Info` (`RF-017`..`RF-022`) + `test_components_tags.py`
- [ ] **M6**: Implementar `Export to Slicer` multiplataforma, `3MF`/`STL`/`STEP`, `Validador Manifold` (`RF-023`), `QuickSketch` bridge (`RF-024`), preset *SketchUp Navigation*, i18n (`pt_BR`/`en_US`), atualizar `package.xml` para `2.0.0` e rodar QA nas 3 plataformas

---

## 🤖 Desenvolvimento Assistido por Agentes (Antigravity / Gemini)

O repositório já está estruturado para desenvolvimento e revisão assistida por agentes de IA no padrão **Antigravity / Gemini**:

- **[`AGENTS.md`](AGENTS.md)**: regras permanentes do projeto, invariantes de arquitetura B-Rep/Coin3D/PySide6 e definição de pronto.
- **Skills de Domínio (`.agents/skills/`)**:
  - [`brep-direct-modeling`](.agents/skills/brep-direct-modeling/SKILL.md) — algoritmos OpenCASCADE (imprinting, Push/Pull, furo passante, healing, Follow Me).
  - [`coin3d-inference-engine`](.agents/skills/coin3d-inference-engine/SKILL.md) — `SnapEngine`, `SpatialIndex`, travas `Shift`/setas e `OverlayManager`.
  - [`vcb-and-interactive-tools`](.agents/skills/vcb-and-interactive-tools/SKILL.md) — gramática da VCB (`FreeCAD.Units`), `PostAdjust`, `InteractiveTool` e atalhos isolados.
  - [`groups-components-context`](.agents/skills/groups-components-context/SKILL.md) — `SketchPrint::Solid`, Grupos, Componentes (`App::Link`), Tags e `FaceMaterials`.
  - [`slicer-export-validation`](.agents/skills/slicer-export-validation/SKILL.md) — validador *manifold*, `3MF`/`STL`/`STEP` e descoberta multiplataforma de slicers.
  - [`freecad-headless-testing`](.agents/skills/freecad-headless-testing/SKILL.md) — suíte de testes automatizados via `FreeCADCmd`.
- **Plugin de Subagentes (`.agents/plugins/sketchprint-agents/`)**:
  - `sketchprint-geometry-engineer`
  - `sketchprint-viewport-engineer`
  - `sketchprint-tools-engineer`
  - `sketchprint-ui-export-engineer`
  - `sketchprint-qa-reviewer`

---

## 📦 Instalação e Uso da Versão Atual (`v1.0.0`)

Enquanto os milestones da `v2.0.0` estão em desenvolvimento, a branch `main` mantém a **v1.0.0** operacional com três comandos rápidos (`QuickDraw`, `Push/Pull` e `Export to Slicer`).

### Requisitos (`v1.0.0`)
- **FreeCAD**: 1.1+ (ou 1.0+ com PySide6/PySide2)
- **Python**: 3.10+
- **Fatiador**: PrusaSlicer (ou fallback para aplicativo padrão do sistema)

### Instalação via Terminal

Localize o diretório `Mod` do seu usuário no FreeCAD:
- **Linux**: `~/.local/share/FreeCAD/Mod/` (ou `~/.FreeCAD/Mod/` em instalações legadas)
- **macOS**: `~/Library/Application Support/FreeCAD/Mod/`
- **Windows**: `%APPDATA%\FreeCAD\Mod\`

Exemplo (Linux/macOS):

```bash
mkdir -p ~/.local/share/FreeCAD/Mod
cd ~/.local/share/FreeCAD/Mod
git clone https://github.com/ymtec90/SketchPrint.git SketchPrint
```

Para desenvolvimento local via link simbólico:

```bash
ln -s /caminho/para/o/seu/repositorio/SketchPrint ~/.local/share/FreeCAD/Mod/SketchPrint
```

Reinicie o FreeCAD e selecione o workbench **SketchPrint** no seletor de bancadas.

### Ferramentas Disponíveis na `v1.0.0`

1. **QuickDraw** ([`QuickDraw.py`](QuickDraw.py)): selecione uma face plana (ou nada para usar o plano XY) e clique em **QuickDraw** para criar um `Sketcher::SketchObject` ancorado (`FlatFace`) e entrar direto no modo de edição.
2. **Push/Pull** ([`PushPull.py`](PushPull.py)): selecione um `Sketcher::SketchObject`, clique em **Push/Pull** e informe a distância (mm). Valores positivos executam `Part::Extrusion` + `Part::Fuse`; valores negativos executam corte booleano (`Part::Cut`) no sólido base.
3. **Export to Slicer** ([`PrintExport.py`](PrintExport.py)): selecione o sólido finalizado e clique em **Export to Slicer** para exportar `sketchprint_export.stl` no diretório temporário e abrir o **PrusaSlicer** de forma assíncrona.

---

## 🤝 Como Contribuir

Contribuições para implementar os milestones da **v2.0.0** são muito bem-vindas!

1. Leia [`docs/PRD.md`](docs/PRD.md) e [`AGENTS.md`](AGENTS.md) para alinhar-se à arquitetura B-Rep direta.
2. Faça um Fork do repositório e crie uma branch para o milestone/feature (`git checkout -b feat/m1-vcb-inference`).
3. Inclua testes headless (`FreeCADCmd`) em `tests/` cobrindo os critérios de aceite do `RF-xxx` correspondente.
4. Atualize o checklist de tracking neste `README.md` quando concluir um entregável e abra seu Pull Request.

---

## 📄 Licença

Este projeto é software livre, distribuído sob a licença **LGPL-2.1-or-later**. Consulte [`LICENSE`](LICENSE) e [`package.xml`](package.xml) para mais detalhes.
