# SketchPrint Workbench para FreeCAD 🛠️🖨️

**SketchPrint** é um Addon / Workbench para o FreeCAD focado na **modelagem 3D rápida e intuitiva para impressão 3D**, trazendo o fluxo de trabalho direto e ágil consagrado pelo SketchUp para dentro do ambiente paramétrico do FreeCAD.

---

## 🌟 Visão Geral

O objetivo do **SketchPrint** é eliminar atritos no processo de criação de peças físicas para impressão 3D:
- Reduz a quantidade de cliques para iniciar esboços em faces planas.
- Automatiza a decisão de juntar (Pad) ou cortar (Pocket) material ao extrudar.
- Valida a geometria para garantir sólidos estanques (watertight/manifold).
- Exporta e envia a peça diretamente para o seu fatiador favorito (como o **PrusaSlicer**) com 1 único clique.

---

## 🚀 Ferramentas Principais

### 1. 🎨 QuickDraw (`QuickDraw.py`)
- **O que faz**: Permite selecionar qualquer face plana no modelo 3D (ou o plano base XY se nada estiver selecionado) e cria instantaneamente um objeto `Sketcher::SketchObject` mapeado para essa face.
- **Diferencial**: Alinha automaticamente a câmera da viewport 3D no modo **ortogonal** voltado para a face escolhida e abre a edição do esboço na hora.

### 2. 🚜 Push/Pull (`PushPull.py`)
- **O que faz**: Realiza a extrusão rápida de sketches fechados ou faces 2D.
- **Lógica Inteligente**:
  - **Para FORA**: Se a extrusão for realizada para fora do modelo (ou em espaço livre), o comando executa automaticamente uma **Adição / Fusão Booleana (`Part::Fuse` / Pad)**.
  - **Para DENTRO**: Se a extrusão penetrar em um sólido existente, o comando identifica a intersecção de volume e realiza automaticamente um **Corte Booleano (`Part::Cut` / Pocket)**.
- Permite a inserção precisa do valor de extrusão em milímetros através de uma caixa de diálogo integrada.

### 3. 🖨️ PrintExport (`PrintExport.py`)
- **Validação Manifold**: Verifica a integridade da peça (`isClosed`, `isValid`, presença de sólidos) e alerta o usuário no console caso o modelo apresente falhas topológicas antes de fatiar.
- **One-Click Export**: Converte a geometria em uma malha de alta precisão e a exporta no formato preferencial **`.3mf`** (ou `.stl`) diretamente na pasta do projeto.
- **Integração com PrusaSlicer**: Procura fatiadores instalados no sistema (`prusa-slicer`, `OrcaSlicer`, `bambustudio`, `slic3r`) e abre a peça exportada automaticamente no fatiador.

---

## 📦 Como Instalar no Linux

Para instalar o **SketchPrint** manualmente no seu FreeCAD no Linux, siga os passos abaixo:

### Passo 1: Localizar o diretório `Mod` do FreeCAD

No Linux, a pasta de módulos/addons do FreeCAD geralmente fica localizada em:

```bash
~/.local/share/FreeCAD/Mod/
# ou em versões legadas:
~/.FreeCAD/Mod/
```

### Passo 2: Clonar ou copiar a pasta `SketchPrint`

Crie um link simbólico ou copie o diretório `SketchPrint` para dentro da pasta `Mod`:

```bash
# Exemplo utilizando link simbólico (ideal para desenvolvimento):
mkdir -p ~/.local/share/FreeCAD/Mod
ln -s /caminho/para/este/repositorio/SketchPrint ~/.local/share/FreeCAD/Mod/SketchPrint
```

Ou se preferir copiar diretamente:

```bash
cp -r SketchPrint ~/.local/share/FreeCAD/Mod/
```

### Passo 3: Reiniciar o FreeCAD

Abra o FreeCAD. O workbench **SketchPrint** aparecerá no menu seletor de Workbenches e no Gerenciador de Addons.

---

## 📂 Estrutura do Repositório

```
SketchPrint/
├── __init__.py          # Entrada do pacote Python
├── Init.py              # Inicialização base do Addon no FreeCAD
├── InitGui.py           # Configuração do Workbench, barras de ferramentas e menus
├── QuickDraw.py         # Ferramenta QuickDraw (desenho rápido em face)
├── PushPull.py          # Ferramenta Push/Pull (extrusão e corte automático)
├── PrintExport.py       # Validação manifold, exportação 3MF e envio para fatiador
├── package.xml          # Manifesto do Gerenciador de Addons do FreeCAD
├── .gitignore           # Arquivos ignorados pelo Git
└── Resources/
    └── icons/
        └── SketchPrint.svg  # Ícone vetorial oficial do Workbench
```

---

## 📄 Licença

Este projeto é disponibilizado sob a licença **LGPL-2.1-or-later**. Sinta-se à vontade para contribuir e aprimorar o fluxo de modelagem rápida no FreeCAD!
