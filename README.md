# SketchPrint Workbench para FreeCAD 🛠️🖨️
*Versão 1.0.0*

**SketchPrint** é uma extensão (Workbench) para o FreeCAD 1.1+ projetada para transformar a experiência de modelagem tridimensional, trazendo a agilidade e a fluidez do estilo Push/Pull consagrado pelo SketchUp diretamente para o ecossistema paramétrico do FreeCAD.

---

## Visão Geral

A criação de peças físicas para impressão 3D em CADs paramétricos tradicionais frequentemente exige uma sequência repetitiva e burocrática de operações: selecionar um plano de trabalho, criar manualmente um esboço ancorado, alinhar a visualização da câmera, definir restrições, extrudar ou cortar material e, finalmente, exportar o arquivo para o fatiador.

O **SketchPrint** foi desenvolvido para eliminar completamente o atrito operacional dessa cadeia. Ele unifica a criação geométrica e o envio para a manufatura aditiva em um fluxo contínuo e sem interrupções.

### O Problema que o Addon Resolve
1. **Redução drástica da quantidade de cliques**: A ferramenta **QuickDraw** permite selecionar qualquer face plana no modelo tridimensional e instanciar um esboço ancorado com alinhamento de câmera em um único comando.
2. **Lógica booleana automática**: A ferramenta **Push/Pull** interpreta a intenção de projeto através da direção e do sinal do valor numérico inserido pelo usuário. Valores positivos geram extrusões unificadas por união booleana (`Part::Fuse`), enquanto valores negativos executam cortes booleanos precisos (`Part::Cut`) no sólido base ancorado.
3. **Ponte direta para a fabricação aditiva**: A ferramenta **Export to Slicer** valida o objeto selecionado, gera uma malha STL limpa no diretório temporário do sistema e abre instantaneamente o **PrusaSlicer** em processo assíncrono via `subprocess.Popen`, sem travar a interface do FreeCAD.

---

## Filosofia Open-Source

O SketchPrint é fundado no compromisso inegociável com o software livre e o conhecimento aberto. Acreditamos que a soberania tecnológica do projetista e a liberdade de criação exigem ferramentas que pertençam integralmente à comunidade.

Ao unir o poder do **FreeCAD** (modelador paramétrico de código aberto de classe mundial) com o **PrusaSlicer** (fatiador líder de mercado baseado em código aberto), o SketchPrint estabelece uma esteira de modelagem e fabricação digital 100% livre de licenças proprietárias, formatos fechados ou assinaturas por software.

Todo o ecossistema funciona de maneira transparente, auditável e extensível pela comunidade global de desenvolvedores e entusiastas da impressão 3D.

---

## Guia de Instalação (Linux)

Para instalar e utilizar o **SketchPrint** no seu ambiente Linux, siga as instruções detalhadas a seguir.

### Requisitos de Sistema
- **FreeCAD**: Versão 1.1 ou superior.
- **Python**: Versão 3.10 ou superior.
- **Fatiador (Recomendado)**: PrusaSlicer instalado no sistema.

### Passo 1: Localizar o Diretório `Mod` do FreeCAD
No sistema operacional Linux, o FreeCAD armazena os workbenches e addons do usuário na pasta de módulos do perfil local. Dependendo da sua distribuição e do método de instalação do FreeCAD, o diretório principal estará localizado em:

```bash
~/.local/share/FreeCAD/Mod/
```

Ou, em instalações legadas:

```bash
~/.FreeCAD/Mod/
```

### Passo 2: Clonar o Repositório
Abra o seu terminal e navegue até a pasta de módulos do FreeCAD:

```bash
cd ~/.local/share/FreeCAD/Mod/
```

Clone o repositório oficial do SketchPrint diretamente para a pasta `Mod`:

```bash
git clone https://github.com/example/SketchPrint.git SketchPrint
```

Caso você já possua a pasta do repositório em outro local do seu disco rígido (por exemplo, na sua pasta de projetos), você pode criar um link simbólico para facilitar o desenvolvimento:

```bash
mkdir -p ~/.local/share/FreeCAD/Mod
ln -s /caminho/para/o/seu/repositorio/SketchPrint ~/.local/share/FreeCAD/Mod/SketchPrint
```

### Passo 3: Inicialização no FreeCAD
Após clonar ou vincular o repositório, abra o FreeCAD. O workbench **SketchPrint** estará disponível imediatamente no menu seletor de bancadas de trabalho e no Gerenciador de Addons.

---

## Manual de Uso Detalhado

O SketchPrint é composto por três ferramentas principais projetadas para agir em sequência lógica.

### 1. 🎨 QuickDraw (Desenho Rápido em Face)
A ferramenta QuickDraw elimina os passos intermediários da criação de esboços paramétricos em superfícies tridimensionais.

#### Como Utilizar:
1. No ambiente 3D do FreeCAD, selecione a face plana onde deseja desenhar a nova geometria.
2. Clique no ícone do **QuickDraw** na barra de ferramentas ou no menu SketchPrint.
3. O addon criará automaticamente um objeto `Sketcher::SketchObject` ancorado à face através de `AttachmentSupport` com o modo de mapeamento `FlatFace`.
4. Caso nenhuma face esteja selecionada, o QuickDraw criará o esboço no plano XY de origem por padrão.
5. O FreeCAD ativará imediatamente o modo de edição do esboço para que você desenhe os perfis geométricos desejados.

---

### 2. 🚜 Push/Pull (Empurrar / Puxar Dinâmico)
A ferramenta Push/Pull simula a modelagem direta e intuitiva de empurrar e puxar volumes a partir de esboços selecionados.

#### Como Utilizar:
1. Selecione na árvore de modelos ou na viewport o objeto `Sketcher::SketchObject` contendo o perfil geométrico fechado.
2. Acione o comando **Push/Pull**.
3. Uma janela de diálogo simples (`QInputDialog.getDouble`) solicitará a entrada do valor numérico para a **Distância (mm)**.
4. **Adição de Material (Valor Positivo, ex: `15.0`)**:
   - O comando cria uma extrusão (`Part::Extrusion`) na direção da Normal do esboço.
   - Em seguida, identifica o sólido base ancorado ao sketch e executa uma União Booleana (`Part::Fuse`), fundindo o novo volume ao sólido original de forma estanque e paramétrica.
   - O repositório de visualização oculta o esboço e o sólido base original, exibindo unicamente a peça unificada gerada pelo `Part::Fuse`.
5. **Corte de Material (Valor Negativo, ex: `-10.0`)**:
   - O comando gera uma extrusão com valor absoluto no sentido inverso (para dentro da peça).
   - Identifica automaticamente o sólido base através de `sketch.AttachmentSupport[0][0]` e executa um Corte Booleano (`Part::Cut`), subtraindo o volume interno.
   - A árvore de visualização oculta a extrusão intermediária, o esboço e a peça base original, exibindo apenas a peça resultante com o corte efetuado.

---

### 3. 🖨️ Export to Slicer (One-Click 3D Print Bridge)
A ferramenta Export to Slicer realiza a transição contínua da modelagem para a preparação de fatiamento.

#### Como Utilizar:
1. Selecione a peça 3D finalizada na árvore de objetos do FreeCAD.
2. Clique no botão **Export to Slicer**.
3. O comando valida a presença da propriedade de geometria 3D (`Shape`).
4. Utiliza o módulo `Mesh` do FreeCAD para exportar silenciosamente a geometria em formato STL de alta definição para o arquivo temporário `sketchprint_export.stl` na pasta `/tmp` do sistema.
5. Invoca assincronamente o executável do **PrusaSlicer** através da biblioteca `subprocess.Popen`, enviando o arquivo STL gerado como argumento.
6. A interface gráfica do FreeCAD permanece totalmente livre e responsiva durante a abertura e operação do fatiador.

---

## Roadmap e Contribuição

O desenvolvimento do SketchPrint é mantido ativamente pela comunidade open-source. Planejamos expandir as capacidades do workbench nas próximas versões.

### Próximos Passos (Roadmap 1.1+)
- **Detecção automática de perfis múltiplos**: Suporte a extrusões de esboços com múltiplos contornos concêntricos e ilhas internas.
- **Preview interativo na Viewport**: Manipulador numérico na tela para arrastar a distância de extrusão com feedback visual em tempo real.
- **Suporte a perfis de fatiadores configuráveis**: Permissão para definir parâmetros personalizados de linha de comando para PrusaSlicer, OrcaSlicer e Bambu Studio através das Preferências do FreeCAD.

### Como Contribuir
Contribuições são extremamente bem-vindas! Se você deseja relatar bugs, sugerir novas funcionalidades ou enviar código:
1. Faça um Fork do repositório no GitHub.
2. Crie uma branch para a sua funcionalidade (`git checkout -b feature/minha-funcionalidade`).
3. Faça o commit das suas alterações respeitando os padrões de estilo do projeto.
4. Abra um Pull Request detalhado descrevendo as melhorias implementadas.

---

## Licença

Este projeto é software livre, distribuído sob a licença **LGPL-2.1-or-later**. Consulte o manifesto `package.xml` para obter mais detalhes sobre autoria e termos de uso.

