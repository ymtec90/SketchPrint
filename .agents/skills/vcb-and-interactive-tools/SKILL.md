---
name: vcb-and-interactive-tools
description: >-
  Use this skill when implementing the Value Control Box (VCB) parser and widget,
  FreeCAD.Units conversion, post-operation live adjustment, viewport shortcut
  filtering, atomic FreeCAD transactions, or interactive tool state machines.
---

# VCB, Unidades & Ferramentas Interativas

Use esta skill ao implementar ou alterar `sketchprint/core/`, `sketchprint/tools/` ou `sketchprint/ui/vcb_widget.py` (conforme Seções 5.3, 6, 7.2 e 8.2 do `docs/PRD.md`).

## Invariantes Obrigatórios

1. **VCB sem clique prévio**: digitar números, `-`, unidades, `*`, `/` ou `s` enquanto uma ferramenta está ativa (ou no estado `CommittedPostAdjust`) deve alimentar o buffer da VCB automaticamente, sem exigir clique na barra de status.
2. **Ajuste Pós-Operação (`PostAdjust`)**:
   - Após confirmar uma ação (ex.: Push/Pull, Linha, Retângulo, Mover/Copiar, Polígono), a ferramenta entra em `CommittedPostAdjust`.
   - Enquanto não houver novo clique, troca de ferramenta ou `Esc`, uma nova entrada na VCB + `Enter` deve re-executar a última operação com o novo parâmetro **dentro da mesma transação lógica de Undo** (ou revertendo o passo anterior e aplicando o novo atomicamente).
3. **Gramática Formal da VCB (`vcb_parser.py`)**:
   - Escalares com unidades via `FreeCAD.Units.Quantity`: `25`, `-12.5`, `12mm`, `2.5m`, `3/4"`, `1' 6"`.
   - Pares 2D: suportar `100,50` e `100;50` (tratando corretamente locales com vírgula decimal como `pt_BR`, onde `,` é decimal e `;` separa coordenadas, aceitando `,` como separador quando não há ambiguidade).
   - Modificadores de array: `*5`, `5*`, `5x` (N cópias adicionais), `/4` (N cópias distribuídas entre origem e destino).
   - Lados de polígono: `6s`, `8s`, `48s`.
   - Ângulos: `45`, `45°`, `-30deg`.
   - Escala / Espelho: `-1`, `1.5`, `1.5;1;2`, ou absoluto com unidade (`250mm`).
4. **Isolamento de Atalhos (`shortcut_filter.py`)**:
   - Instalar `QEventFilter` apenas no widget da viewport 3D (`View3DInventorViewer`), ignorando eventos quando o foco estiver na Tree View, em modais, ou em campos de texto editáveis.
   - Nunca sequestrar `Space` quando a Tree View estiver focada.
5. **Máquina de Estados `InteractiveTool`**:
   - Estados padrão: `Idle -> PickOrigin -> DraggingPreview -> CommittedPostAdjust -> Idle`.
   - Sempre abrir/comitar/abortar transações via `transactions.py` (`doc.openTransaction` / `commitTransaction` / `abortTransaction`) e limpar `OverlayManager` no `deactivate()` e `abort()`.

## Verificação

- Execute `test_vcb_parser.py` headless cobrindo todos os padrões da gramática (incluindo entradas inválidas, unidades imperiais/métricas e locales `,`/`.`).
- Valide em testes que `Esc` cancela o preview atual sem corromper o documento nem deixar transações abertas no `ActiveDocument`.
