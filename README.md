# SketchPrint Workbench para FreeCAD (`v2.0.1`) 🛠️🖨️

> **Versão Atual:** `v2.0.1` (Milestone M7 — Icon System `64×64` & Cursores Contextuais)  
> **Compatibilidade:** FreeCAD **1.0+** / **1.1+** (Linux, macOS e Windows) | **Python:** 3.10+ (`PySide6`)  
> **Licença:** LGPL-2.1-or-later ([`LICENSE`](LICENSE) | [`package.xml`](package.xml))

O **SketchPrint** é um Workbench Open Source para **FreeCAD** que une a fluidez da **modelagem direta estilo SketchUp** — desenho na viewport com motor de inferência 3D, divisão automática de faces (*face imprinting*), Push/Pull interativo ao vivo e caixa de medidas **VCB** — à precisão das **curvas analíticas B-Rep do OpenCASCADE** e a uma ponte completa de fabricação para **impressão 3D, marcenaria, arquitetura e CAD mecânico**.

---

## ✨ Principais Recursos (`v2.0.0`)

### 1. Motor de Inferência 3D, VCB & Desenho Direto B-Rep
- **Motor de Inferência (`SnapEngine`)**: snaps priorizados por cor (*Endpoint*, *Midpoint*, *Intersection*, *On Edge*, *Center*, *Quadrant*, *On Face*, *From-Point dwell*, *Parallel/Perpendicular/Tangent*) com travas direcionais via **`Shift`** e **setas** (`→` X, `←` Y, `↑` Z, `↓` normal/paralelo).
- **VCB (Value Control Box) + *Post-Adjust***: entrada de medidas no rodapé com suporte a `FreeCAD.Units` (`25`, `2.5m`, `3/4"`, `100,50`, `*N`, `/N`, `Ns`, `45°`, `-1`) e ajuste paramétrico instantâneo logo após confirmar uma operação, dentro de um único passo de `Undo`.
- **Desenho Direto com *Face Splitting* Automático**: `Selecionar (Space)`, `Linha (L)`, `Retângulo (R)`, `Retângulo Rotacionado`, `Círculo (C)` e `Arco 2pt/3pt (A)` gerando `Part.Circle` / `Part.ArcOfCircle` analíticos reais (zero facetas), `Polígono` (`Ns`) e `Offset (F)`.

### 2. Edição 3D, Transformações & Booleanas Diretas
- **Push/Pull Interativo (`P`)**: adição (`Fuse`), corte e **furo passante automático** em blocos e paredes, duplo clique para repetir a última distância e `Ctrl` (`Alt/Option` no macOS) para criar nova face.
- **Borracha (`E`)**: remove arestas com cura coplanar automática de faces adjacentes (`Shift` suaviza/oculta arestas visualmente).
- **Mover/Copiar (`M`), Rotacionar (`Q`), Escalar (`S`)**: arraste direto sobre faces, arestas ou corpos, arrays lineares e radiais (`*N` / `/N`), bounding box de **26 alças** e espelho exato com `-1`.
- **Follow Me, Chanfro/Fillet & Booleanas**: varredura sólida (`MakePipeShell`) ao longo de caminhos fechados/abertos, `Fillet` / `Chamfer` direto com guarda de raio máximo e booleanas (`Union`, `Subtract`, `Intersect`, `Trim`) com validação *manifold* prévia.

### 3. Organização, Guias, Acabamento & Navegação
- **Grupos, Componentes (`App::Link`) e Edição *in-place***: `Make Group`, `Make Component (G)`, `Make Unique` e `Explode` com *imprinting*, propagando alterações entre instâncias sincronizadas sem duplicar geometria.
- **Trena (`T`), Transferidor & Cotas 3D**: linhas/pontos-guia sem dividir faces B-Rep, **rescale do contexto ativo** via Trena e cotas lineares/radiais associativas.
- **Tags, Materiais (`B`) & Painéis**: visibilidade por camadas desacoplada da hierarquia, **Balde de Tinta (`B`)** por face/grupo com conta-gotas (`Alt`), **Entity Info** e preset opcional **SketchUp Navigation** (Botão Meio = Órbita, `Shift` + Meio = Pan, Roda = Zoom, `Shift+Z` = Zoom Extents).

### 4. Ponte de Fabricação (`3MF` / `STL` / `STEP`) & `QuickSketch`
- **Validador *Manifold* Pré-Exportação**: verifica solidez estanque (`isValid()`, `isClosed()`, volume positivo e detecção de arestas nuas incluindo superfícies periódicas) destacando problemas na viewport antes do fatiamento.
- **Exportação Multi-Formato**: **3MF** multi-peça em milímetros preservando cores por face/material, **STL Binário** com controle fino de deflexão linear/angular e **STEP** preservando superfícies analíticas exatas.
- **Export to Slicer (One-Click)**: descoberta automática multiplataforma (**OrcaSlicer**, **PrusaSlicer**, **Bambu Studio**, **UltiMaker Cura** e executável customizado) em Linux (`PATH` + Flatpak), macOS e Windows com execução assíncrona.
- **QuickSketch Bridge**: ponte opcional com o `Sketcher::SketchObject` (`FlatFace`) permitindo imprimir contornos paramétricos fechados diretamente no `SketchPrint::Solid`.

---

## ⌨️ Atalhos Principais (Viewport 3D)

| Tecla | Ferramenta | Tecla | Ferramenta / Modificador |
| :---: | :--- | :---: | :--- |
| `Space` | Selecionar (sem bloquear a Tree View) | `P` | Push/Pull |
| `L` | Linha | `M` | Mover / Copiar (`*N`, `/N`) |
| `R` | Retângulo | `Q` | Rotacionar / Copiar |
| `C` | Círculo Analítico | `S` | Escalar / Espelhar (`-1`) |
| `A` | Arco 2 Pontos | `E` | Borracha (cura coplanar / `Shift` suaviza) |
| `F` | Offset em Face | `T` | Trena / Linhas-Guia |
| `G` | Criar Componente (`App::Link`) | `B` | Balde de Tinta (`Alt` = conta-gotas) |
| `Shift` / Setas | Trava de inferência / eixo | `Esc` / `Enter` | Cancela etapa / Confirma VCB |

---

## 📦 Instalação

Localize a pasta `Mod` de usuário do FreeCAD no seu sistema:
- **Linux**: `~/.local/share/FreeCAD/Mod/`
- **macOS**: `~/Library/Application Support/FreeCAD/Mod/`
- **Windows**: `%APPDATA%\FreeCAD\Mod\`

### Instalação via Git (`Mod/`)

```bash
git clone https://github.com/ymtec90/SketchPrint.git ~/.local/share/FreeCAD/Mod/SketchPrint
```

### Instalação para Desenvolvimento (Link Simbólico ou `pip`)

```bash
ln -s /caminho/para/SketchPrint ~/.local/share/FreeCAD/Mod/SketchPrint
```

Ou como pacote Python compatível com o namespace `freecad.sketchprint` (via [`pyproject.toml`](pyproject.toml)):

```bash
pip install -e .
```

Reinicie o FreeCAD e selecione **SketchPrint** no seletor de bancadas.

---

## 🗂️ Estrutura do Projeto (Resumo)

O repositório segue o padrão **FreeCAD Workbench Starter Kit** (`freecad/sketchprint/`) com compatibilidade clássica na raiz (`Init.py`, `InitGui.py`), manifesto oficial [`package.xml`](package.xml) para o Addon Manager e separação estrita entre núcleo headless testável em `FreeCADCmd` e camada visual Qt/Coin3D:

- [`freecad/sketchprint/`](freecad/sketchprint/) + [`Init.py`](Init.py) / [`InitGui.py`](InitGui.py): registro do workbench, 5 toolbars e menus contextuais.
- [`sketchprint/core/`](sketchprint/core/): preferências (`ParamGet`), transações atômicas + *Post-Adjust*, parser da VCB (`FreeCAD.Units`), filtro de atalhos e catálogo i18n (`pt_BR` / `en_US`).
- [`sketchprint/geometry/`](sketchprint/geometry/): algoritmos OpenCASCADE B-Rep 100% headless (*imprinting*, Push/Pull, *healing*, transformações, Follow Me, Fillet/Chamfer, booleanas e validador *manifold*).
- [`sketchprint/inference/`](sketchprint/inference/) e [`sketchprint/viewport/`](sketchprint/viewport/): `SnapEngine`, `SpatialIndex`, `OverlayManager` Coin3D e preset `SketchUp Navigation`.
- [`sketchprint/objects/`](sketchprint/objects/), [`sketchprint/tools/`](sketchprint/tools/) e [`sketchprint/ui/`](sketchprint/ui/): proxies `FeaturePython` (`Solid`, `Group`, `ComponentDef`/`App::Link`, `TagStore`, guias/cotas), ferramentas interativas e painéis PySide6.
- [`sketchprint/export/`](sketchprint/export/): exportação **3MF / STL / STEP** e descoberta multiplataforma de fatiadores.
- [`tests/`](tests/): suíte automatizada executável via `FreeCADCmd` e Python puro.

Para detalhes completos da arquitetura, diagramas de camadas e fluxo B-Rep, consulte [`ARCHITECTURE.md`](ARCHITECTURE.md).

---

## 🤝 Colaboração (Resumo)

1. Leia [`ARCHITECTURE.md`](ARCHITECTURE.md), [`CONTRIBUTING.md`](CONTRIBUTING.md) e [`AGENTS.md`](AGENTS.md) para alinhar-se aos invariantes de modelagem direta B-Rep e separação headless/GUI.
2. Crie uma branch a partir da `main` (`git checkout -b feat/sua-melhoria`).
3. Mantenha `sketchprint/geometry/`, `sketchprint/export/` e `sketchprint/core/vcb_parser.py` livres de imports de GUI (`FreeCADGui`, `PySide6`, `pivy`).
4. Adicione testes em [`tests/`](tests/) e valide toda a suíte via `FreeCADCmd` antes de abrir seu Pull Request.

Instruções passo a passo e comandos de teste estão disponíveis em [`CONTRIBUTING.md`](CONTRIBUTING.md). Consulte também o histórico de versões em [`CHANGELOG.md`](CHANGELOG.md) e o planejamento pós-v2.0 em [`docs/future_steps.md`](docs/future_steps.md).

---

## 📄 Licença

Software livre distribuído sob a licença **LGPL-2.1-or-later**. Consulte [`LICENSE`](LICENSE) e [`package.xml`](package.xml).
