---
name: coin3d-inference-engine
description: >-
  Use this skill when building or debugging the 3D Inference/Snap Engine, spatial
  indexing, B-Rep/Coin3D raycasting, axis/direction locks, From-Point hover
  tracking, or temporary Coin3D/Pivy visual overlays and 3D gizmos in SketchPrint.
---

# Coin3D Overlays & 3D Inference Engine

Use esta skill ao trabalhar em `sketchprint/inference/` e `sketchprint/viewport/` (conforme Seções 5 e 8 do `docs/PRD.md`).

## Invariantes Obrigatórios

1. **Isolamento do Scenegraph (`OverlayManager`)**:
   - Todo gráfico temporário (linhas de inferência, marcadores de snap, previews fantasma, transferidor, bounding box de 26 alças) **deve** ficar dentro de um único `SoSeparator` dedicado.
   - A remoção do `SoSeparator` ao desativar/cancelar/falhar uma ferramenta deve ocorrer sempre em `try ... finally`, garantindo zero nós órfãos na cena do FreeCAD.
2. **Alvo de Performance (`RNF-001`)**:
   - Manter ≥ 30 FPS em cenas até 500 faces e ≥ 60 FPS em cenas simples.
   - Nunca percorrer todas as faces/vértices do documento por força bruta a cada `MouseMove`; utilize `SpatialIndex` em cache (invalidado apenas após commit geométrico) + `SoRayPickAction` para pré-filtrar alvos sob o cursor.

## Especificação Visual das Inferências (Seção 5.1 do PRD)

Implemente exatamente a tabela de cores, formas e prioridades:

| Prioridade | Tipo | Cor Hex | Marcador Coin3D (Screen-Space) |
| :---: | :--- | :---: | :--- |
| 1 | `Endpoint` | `#2E7D32` | Círculo preenchido verde |
| 2 | `Intersection` | `#111111` | Cruz `X` com halo de contraste |
| 3 | `Midpoint` | `#00ACC1` | Círculo vazado espesso ciano |
| 4 | `Center` / `Quadrant` | `#558B2F` | Alvo circular verde-oliva |
| 5 | `GuidePoint` / `OnGuide` | `#424242` | Losango tracejado grafite |
| 6 | `OnEdge` | `#E53935` | Quadrado vermelho |
| 6 | `Parallel`/`Perp`/`Tangent` | `#D81B60` | Linha magenta + tooltip relacional |
| 7 | `OnFace` | `#1E88E5` | Losango azul |
| 7 | `FromPoint` (hover ~300 ms) | Eixo ou `#D81B60` | Linha pontilhada de alinhamento |
| 8 | `OnAxisX` / `Y` / `Z` | `#E53935` / `#43A047` / `#1E88E5` | Linha de direção colorida |

## Travas de Direção e Plano (Seção 5.2 do PRD)

- `Shift` (segurar): trava o vetor ou plano inferido atual e projeta o cursor sobre a reta/plano travado para alinhar com qualquer ponto de referência 3D distante.
- Setas (toggle): `→` trava Eixo X, `←` trava Eixo Y, `↑` trava Eixo Z, `↓` alterna trava Paralela/Perpendicular à aresta de referência ou Normal à Face sob o cursor.
- Regras de `FromPoint`: manter o cursor estacionário (~300 ms) sobre um vértice/ponto registra até 2 pontos de referência recentes para gerar linhas pontilhadas de alinhamento axial/perpendicular.

## Dicas de Implementação Pivy / Coin3D

- Use nós `SoAnnotation` / `SoDepthBuffer` configurado quando marcadores e eixos precisarem ficar legíveis sobre faces sem *z-fighting*, e `SoScale` ajustado pela câmera ou `SoMarkerSet` para tamanho constante em pixels.
- Desabilite `pick` nos nós do overlay temporário (`SoPickStyle.UNPICKABLE`) para que o preview fantasma não interfira no raycast da própria geometria do modelo!

## Verificação

- Teste unitariamente o `SpatialIndex`, prioridades de snap e projeções `Shift`/setas de forma headless (`FreeCADCmd`) com vetores/shapes sintéticos.
- Em GUI, valide ativação/cancelamento (`Esc`) repetido confirmando que o número de filhos do `sceneGraph` retorna exatamente ao estado anterior.
