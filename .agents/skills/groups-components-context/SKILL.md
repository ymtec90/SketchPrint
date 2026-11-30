---
name: groups-components-context
description: >-
  Use this skill when implementing SketchPrint::Solid, SketchPrint::Group,
  SketchPrint::ComponentDef, App::Link component instances, ContextStack in-place
  editing, Tags visibility management, or per-face Materials/Paint Bucket sync.
---

# Grupos, Componentes, Contexto Ativo, Tags e Materiais

Use esta skill ao trabalhar em `sketchprint/objects/` e nos painéis de organização/acabamento em `sketchprint/ui/` (conforme Seções 4 e 6.5 do `docs/PRD.md`).

## Modelo de Objetos no FreeCAD

1. **`SketchPrint::Solid` (`Part::FeaturePython`)**:
   - Armazena toda a geometria "pegajosa" (*sticky*) do contexto em um único `.Shape` composto válido.
   - Propriedades obrigatórias: `SketchPrintType = "Solid"`, `FaceMaterials` (mapeamento persistente por índice/hash de face), `Tag` (`String`).
   - Garante compatibilidade ao abrir `.FCStd` sem o addon instalado (`RNF-007`), pois `.Shape` é padrão do FreeCAD.
2. **`SketchPrint::Group`**:
   - Isola geometria evitando fusão/imprinting automático com objetos externos até o usuário entrar no contexto.
   - Suporta `Explode` (dissolve o grupo e executa *face imprinting* no contexto pai).
3. **`SketchPrint::ComponentDef` + Instâncias `App::Link`**:
   - A definição mestre fica em um container dedicado (`ComponentsLibrary` ou protótipo gerenciado).
   - Todas as cópias/instâncias usam `App::Link` apontando para a `ComponentDef`, permitindo `Placement` e `Scale` individuais com geometria sincronizada em tempo real.
   - Implementar `Make Unique` clonando a `ComponentDef` para desvincular uma instância selecionada.
4. **Edição *In-Place* (`ContextStack`)**:
   - Duplo clique em Grupo/Componente empilha o contexto no `ContextStack` e define o plano/transformação global (`GlobalPlacement`) acumulada.
   - Todas as ferramentas de desenho, snap e B-Rep devem transformar pontos do espaço global da viewport para o espaço local do contexto ativo (`GlobalPlacement.inverse()`).
   - `Esc` ou duplo clique fora desempilha o nível atual.
5. **Tags & Materiais (`FaceMaterials`)**:
   - `Tags` controlam visibilidade transversalmente à hierarquia geométrica sem alterar topologia.
   - `Paint Bucket` (`B`) atualiza `DiffuseColor` por índice de face (ou override de Grupo/Componente); após qualquer operação de `imprinting`/`Push/Pull`, re-mapeie `FaceMaterials` usando correspondência geométrica (normal + centroide).

## Verificação

- Testes headless em `tests/test_components_tags.py`: verificar isolamento de Grupo, sincronização automática entre múltiplas instâncias `App::Link`, comportamento de `Make Unique`, `Explode` com imprinting no pai e alternância de visibilidade por `Tag`.
