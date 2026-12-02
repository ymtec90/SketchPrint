## Resumo
Descreva o que foi alterado e qual requisito (`RF-xxx` / `RNF-xxx` de `docs/PRD.md`) este PR atende.

## Checklist de Qualidade (`CONTRIBUTING.md` & `AGENTS.md`)
- [ ] Operações geométricas mantêm modelagem direta B-Rep sobre `SketchPrint::Solid` (sem histórico oculto).
- [ ] Módulos headless (`sketchprint/geometry/`, `sketchprint/core/vcb_parser.py`, `sketchprint/export/`) continuam com **zero imports** de `FreeCADGui`, `PySide6` ou `pivy`.
- [ ] Nenhum caminho hardcoded como `/tmp` (`tempfile` / `pathlib` utilizado).
- [ ] `freecad/__init__.py` **não** foi criado (conformidade PEP 420).
- [ ] Suíte `tests/` executada via `FreeCADCmd` e Python puro com 100% de aprovação.
- [ ] Strings de UI marcadas com `QT_TRANSLATE_NOOP` / atualizadas em `Resources/translations/` quando aplicável.
