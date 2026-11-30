---
name: brep-direct-modeling
description: >-
  Use this skill when implementing or modifying OpenCASCADE B-Rep direct modeling
  operations in SketchPrint, including face imprinting/splitting, auto-loop face
  creation, interactive Push/Pull (fuse, cut, through-hole), edge healing, direct
  transforms, Follow Me sweeps, quick fillets/chamfers, or solid booleans.
---

# Direct B-Rep Modeling (OpenCASCADE / FreeCAD Part)

Use esta skill sempre que trabalhar em `sketchprint/geometry/` ou em operações geométricas para `RF-002` a `RF-016` descritas em `docs/PRD.md`.

## Invariantes Obrigatórios

1. **Zero dependências de GUI**: nunca importe `FreeCADGui`, `PySide6` ou `pivy` nos módulos de `sketchprint/geometry/`. Toda função deve receber `Part.Shape` / `Part.Face` / `Part.Edge` / vetores `FreeCAD.Vector` e retornar novos `Part.Shape` válidos ou levantar exceções tipadas claras.
2. **Tolerâncias padrão (`RNF-002`)**:
   - Coincidência / snap de vértice: `1e-4 mm`
   - Coplanaridade / ortogonalidade: `1e-5`
   - Área mínima de face válida após splitting: `1e-6 mm²`
   - Nunca relaxe tolerâncias do `.Shape` acima de `1e-2 mm`.
3. **Curvas analíticas reais**: preserve `Part.Circle` e `Part.ArcOfCircle` (nunca discretize em segmentos ao criar `Círculo` ou `Arco`).

## Padrões de Implementação por Operação

### 1. Face Imprinting & Auto-Loop (`imprinting.py`)
- Antes de dividir uma face hospedeira, execute snapping de vértices das novas arestas contra as arestas de fronteira da face dentro de `1e-4 mm` para evitar *slivers* degenerados.
- Use `generalFuse` / `BOPAlgo_Splitter` apenas sobre as faces afetadas quando o sólido for grande, recombinando com o restante do shell/sólido para preservar performance.
- Para circuitos fechados livres coplanares: agrupe com `Part.sortEdges(edges)` e gere `Part.Face(Part.Wire(loop))` verificando orientação da normal.
- Filtre e descarte micro-faces inválidas (`face.Area < 1e-6` ou `not face.isValid()`).

### 2. Push/Pull & Furo Passante (`push_pull_ops.py`)
- **Guarda de face plana**: valide `is_planar_face(face)` antes de operar; rejeite faces curvas com exceção dedicada para a UI informar previsão v2.1.
- **Adição (`distance > 0`)**: extrude a face na direção da normal; se o sólido base existir, execute `Fuse` + `removeSplitter()` seletivo para fundir paredes coplanares contínuas (exceto quando `create_new_face=True` via `Ctrl`, onde a aresta divisória deve ser mantida).
- **Corte / Furo Passante (`distance < 0`)**:
  1. Detecte se a face extrudada para dentro atinge ou ultrapassa uma face oposta paralela dentro da tolerância.
  2. Em caso afirmativo (furo passante), aplique **through-cut oversize** (`0.05 mm` além da face de entrada e da face de saída) antes do `Cut`, evitando películas coplanares residuais do OpenCASCADE.
  3. Aplique `removeSplitter()` e verifique `result.isValid()` e `result.isClosed()`.
- **Propagação de Materiais**: retorne mapeamento de correspondência entre faces originais e faces resultantes para preservar `FaceMaterials`.

### 3. Borracha & Cura Coplanar (`healing.py`)
- Ao remover uma aresta compartilhada por duas faces coplanares (normais iguais dentro de `1e-5`, mesmo material), reconstrua a face unificada via união coplanar + `removeSplitter()` sem apagar arestas de contorno externas.

### 4. Offset, Follow Me, Fillet & Booleanas (`sweep_fillet.py`, `booleans.py`)
- **Offset (`RF-008`)**: utilize `wire.makeOffset2D(dist, join=2)` (interseção limpa em cantos agudos) e faça imprinting quando o offset ocorrer para dentro de uma face existente.
- **Follow Me (`RF-013`)**: utilize `BRepOffsetAPI_MakePipeShell` com modo `CorrectedFrenet` / canto esquadriado (`RightCorner`), garantindo que o perfil seja perpendicular ou devidamente orientado ao início do wire.
- **Fillet/Chamfer (`RF-015`)**: valide que o raio/distância é compatível com as arestas adjacentes antes de executar `makeFillet`/`makeChamfer`.
- **Booleanas (`RF-016`)**: valide previamente `shape.isClosed()` e `shape.isValid()` em ambos os sólidos antes de executar `fuse`, `cut` ou `common`.

## Verificação Obrigatória

Sempre crie/atualize testes headless em `tests/` e execute via `FreeCADCmd` validando:
- `shape.isValid() == True`
- `shape.isClosed() == True` (para sólidos fechados)
- Quantidade esperada de faces/arestas após imprinting, furo passante e cura de borracha
- Preservação de superfícies analíticas (`Part.Cylinder` após Push/Pull de círculo)
