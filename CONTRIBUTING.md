# Guia de Colaboração — SketchPrint v2.0

Contribuições para o **SketchPrint** são muito bem-vindas! Este guia descreve o fluxo de configuração local, os invariantes arquiteturais obrigatórios e os critérios de verificação para qualquer Pull Request.

---

## 1. Pré-requisitos de Desenvolvimento

- **FreeCAD**: `1.0.0+` ou `1.1+` (recomendado) com `FreeCADCmd` disponível no terminal.
- **Python**: `3.10+` (usando **exclusivamente `PySide6`** na camada Qt).
- **Git**: fluxo baseado em fork e branches temáticas (`feat/...`, `fix/...`, `docs/...`).

---

## 2. Configuração do Ambiente Local

Clone o repositório (ou o seu fork) e crie um link simbólico dentro da pasta `Mod` do usuário no FreeCAD, ou instale em modo editável via `pyproject.toml`:

- **Linux**: `~/.local/share/FreeCAD/Mod/SketchPrint`
- **macOS**: `~/Library/Application Support/FreeCAD/Mod/SketchPrint`
- **Windows**: `%APPDATA%\FreeCAD\Mod\SketchPrint`

```bash
git clone https://github.com/ymtec90/SketchPrint.git
ln -s "$(pwd)/SketchPrint" ~/.local/share/FreeCAD/Mod/SketchPrint
```

O layout segue o padrão **FreeCAD Workbench Starter Kit** ([`freecad/sketchprint/`](freecad/sketchprint/)), mantendo shims de compatibilidade [`Init.py`](Init.py) e [`InitGui.py`](InitGui.py) na raiz.

---

## 3. Invariantes Arquiteturais Obrigatórios

Antes de enviar alterações, garanta aderência integral às regras de [`AGENTS.md`](AGENTS.md) e [`docs/PRD.md`](docs/PRD.md):

1. **Modelagem Direta B-Rep (Sem histórico `PartDesign` oculto)**: operações diretas manipulam `Part.Shape` sobre `SketchPrint::Solid` (`Part::FeaturePython`), preservando árvore limpa.
2. **Curvas Analíticas Reais**: Círculos e Arcos devem usar `Part.Circle` / `Part.ArcOfCircle` sem facetas no B-Rep; geometria facetada pertence exclusivamente à ferramenta `Polígono`.
3. **Separação Headless vs. GUI (`RNF-010`)**: módulos em `sketchprint/geometry/`, `sketchprint/core/vcb_parser.py` e `sketchprint/export/` **nunca** devem importar `FreeCADGui`, `PySide6` ou `pivy` no topo do arquivo.
4. **Transações Atômicas (`RNF-006`)**: qualquer modificação no documento deve utilizar `TransactionManager` (`openTransaction` / `commitTransaction` / `abortTransaction`) e suportar ajuste pós-operação via VCB quando aplicável.
5. **Higiene Coin3D**: overlays temporários ficam restritos ao `OverlayManager` com remoção garantida ao sair/cancelar ferramentas.
6. **Portabilidade & Atalhos (`RNF-003`, `RNF-004`)**: sem caminhos hardcoded como `/tmp` (usar `tempfile` / `pathlib`); atalhos de 1 tecla restritos à Viewport 3D via `ViewportShortcutFilter`.
7. **Padrão PEP 420 Namespace**: **nunca** crie `freecad/__init__.py` dentro do repositório — a pasta `freecad/` é um *namespace package* estendido em runtime pelo FreeCAD.

---

## 4. Como Executar os Testes Automatizados

### Testes Python puros (parser VCB, roteamento de atalhos, descoberta de slicers e conformidade):

```bash
python3 -m unittest discover -s tests -v
```

### Suíte Completa Headless no `FreeCADCmd` (B-Rep, Push/Pull, Transformações, Componentes, Exportação):

- **Linux / Windows (`FreeCADCmd` no PATH)**:
  ```bash
  FreeCADCmd -P . -c << 'EOF'
  import unittest, sys
  res = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover("tests"))
  sys.exit(0 if res.wasSuccessful() else 1)
  EOF
  ```
- **macOS (`FreeCAD.app`)**:
  ```bash
  /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -P . -c << 'EOF'
  import unittest, sys
  res = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover("tests"))
  sys.exit(0 if res.wasSuccessful() else 1)
  EOF
  ```

Todo Pull Request deve aprovar **100% da suíte `tests/`** sem pular ou quebrar casos existentes e incluir novos testes cobrindo a alteração proposta.

---

## 5. Checklist de Pull Request & Fluxo com Agentes

- [ ] Referenciar o requisito (`RF-xxx` / `RNF-xxx`) de [`docs/PRD.md`](docs/PRD.md) na descrição do PR.
- [ ] Confirmar zero imports de GUI no topo de módulos headless (`test_headless_isolation*`).
- [ ] Atualizar strings de interface com `QT_TRANSLATE_NOOP` e arquivos `.ts` em `Resources/translations/` quando adicionar novos comandos/UI.
- [ ] Garantir conformidade com [`package.xml`](package.xml) (`Format 1`) e [`pyproject.toml`](pyproject.toml).

O repositório também conta com regras e habilidades especializadas para assistência por IA em [`AGENTS.md`](AGENTS.md) e `.agents/skills/`.

---

## 6. Publicação de Releases (SemVer)

1. Atualize a nova versão com paridade exata em:
   - [`package.xml`](package.xml) (`<version>X.Y.Z</version>`)
   - [`pyproject.toml`](pyproject.toml) (`version = "X.Y.Z"`)
   - [`sketchprint/__init__.py`](sketchprint/__init__.py) (`__version__ = "X.Y.Z"`)
   - [`__init__.py`](__init__.py) (`__version__ = "X.Y.Z"`)
   - [`CHANGELOG.md`](CHANGELOG.md) (nova seção `## [X.Y.Z] - YYYY-MM-DD`)
2. Execute a suíte completa no `FreeCADCmd` e em Python puro.
3. Crie a tag anotada localmente e suba branch + tag em conjunto (recomendado), ou deixe o workflow criar automaticamente ao subir o bump na `main`:
   ```bash
   git tag -a X.Y.Z -m "Release X.Y.Z: resumo da release"
   git push origin main --follow-tags
   ```
   > O workflow [`.github/workflows/release.yml`](.github/workflows/release.yml) detecta bumps novos em `main` (criando e enviando a tag caso ainda não exista no remoto, sem tocar em tags já existentes como `2.0.0`) ou processa diretamente o push da tag semântica para publicar a GitHub Release com as notas de `CHANGELOG.md`.
