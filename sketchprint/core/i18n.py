"""Internationalization (i18n) catalog and Qt Linguist integration (RNF-008, headless-safe)."""

from __future__ import annotations

import locale
import pathlib
from typing import Any, Dict, Optional

ADDON_DIR = pathlib.Path(__file__).resolve().parent.parent.parent
SUPPORTED_LOCALES = ("pt_BR", "en_US")

TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "pt_BR": {
        "SketchPrint": "SketchPrint",
        "Direct B-Rep modeling (SketchUp-style) for 3D printing & CAD": (
            "Modelagem direta B-Rep (estilo SketchUp) para impressao 3D e CAD"
        ),
        "SketchPrint - Selection": "SketchPrint - Selecao",
        "SketchPrint - Drawing": "SketchPrint - Desenho",
        "SketchPrint - 3D Edit": "SketchPrint - Edicao 3D",
        "SketchPrint - Construction": "SketchPrint - Construcao",
        "SketchPrint - Manufacturing": "SketchPrint - Fabricacao",
        "Export to Slicer": "Exportar para Fatiador",
        "Validate manifold and send selected/visible solids directly to configured slicer": (
            "Valida manifold e envia os solidos selecionados/visiveis diretamente para o fatiador configurado"
        ),
        "Export 3MF / STL / STEP": "Exportar 3MF / STL / STEP",
        "Export selected or visible models as 3MF, Binary STL, or analytic STEP": (
            "Exporta modelos selecionados ou visiveis em 3MF, STL Binario ou STEP analitico"
        ),
        "Validate Solid (Manifold)": "Verificar Solido (Manifold)",
        "Check selected or visible objects for closed watertight manifold geometry": (
            "Verifica se os objetos selecionados ou visiveis sao solidos fechados e estanques"
        ),
        "QuickSketch (Bridge)": "QuickSketch (Ponte Sketcher)",
        "Create an anchored Sketcher::SketchObject on a planar face (v1.0 compatibility)": (
            "Cria um Sketcher::SketchObject ancorado em uma face plana (compatibilidade v1.0)"
        ),
        "Imprint QuickSketch": "Imprimir QuickSketch no Solido",
        "Convert closed Sketcher edges into imprinted direct B-Rep faces on SketchPrint::Solid": (
            "Converte arestas fechadas do Sketcher em faces B-Rep diretas no SketchPrint::Solid"
        ),
        "SketchPrint Preferences": "Preferencias do SketchPrint",
        "Configure slicer, tessellation, SketchUp navigation preset, and language": (
            "Configura fatiador, tesselacao, preset SketchUp Navigation e idioma"
        ),
        "Solid is valid and watertight (manifold).": "Solido valido e estanque (manifold).",
        "Non-manifold geometry detected!": "Geometria nao-manifold detectada!",
        "Export completed successfully.": "Exportacao concluida com sucesso.",
        "No valid objects found to export.": "Nenhum objeto valido encontrado para exportacao.",
        "Navigation Preset": "Preset de Navegacao",
        "FreeCAD Default": "Padrao do FreeCAD",
        "SketchUp Navigation (Middle Orbit / Shift+Middle Pan / Wheel Zoom)": (
            "Navegacao SketchUp (Botao Meio Orbita / Shift+Meio Pan / Roda Zoom)"
        ),
        "Slicer Profile": "Perfil do Fatiador",
        "Custom Slicer Path": "Executavel Customizado",
        "Default Export Format": "Formato Padrao de Exportacao",
        "Linear Deflection (mm)": "Deflexao Linear (mm)",
        "Angular Deflection (deg)": "Deflexao Angular (graus)",
        "Validate Manifold Before Export": "Validar Manifold Antes de Exportar",
        "Export Visible Tags Only": "Exportar Apenas Tags Visiveis",
        "Language": "Idioma",
        "Material:": "Material:",
        "Balde de Tinta (B): clique em face ou grupo para aplicar material | Alt+clique = conta-gotas": (
            "Balde de Tinta (B): clique em face ou grupo para aplicar material | Alt+clique = conta-gotas"
        ),
    },
    "en_US": {
        "SketchPrint": "SketchPrint",
        "Direct B-Rep modeling (SketchUp-style) for 3D printing & CAD": (
            "Direct B-Rep modeling (SketchUp-style) for 3D printing & CAD"
        ),
        "SketchPrint - Selection": "SketchPrint - Selection",
        "SketchPrint - Drawing": "SketchPrint - Drawing",
        "SketchPrint - 3D Edit": "SketchPrint - 3D Edit",
        "SketchPrint - Construction": "SketchPrint - Construction",
        "SketchPrint - Manufacturing": "SketchPrint - Manufacturing",
        "Export to Slicer": "Export to Slicer",
        "Validate manifold and send selected/visible solids directly to configured slicer": (
            "Validate manifold and send selected/visible solids directly to configured slicer"
        ),
        "Export 3MF / STL / STEP": "Export 3MF / STL / STEP",
        "Export selected or visible models as 3MF, Binary STL, or analytic STEP": (
            "Export selected or visible models as 3MF, Binary STL, or analytic STEP"
        ),
        "Validate Solid (Manifold)": "Validate Solid (Manifold)",
        "Check selected or visible objects for closed watertight manifold geometry": (
            "Check selected or visible objects for closed watertight manifold geometry"
        ),
        "QuickSketch (Bridge)": "QuickSketch (Bridge)",
        "Create an anchored Sketcher::SketchObject on a planar face (v1.0 compatibility)": (
            "Create an anchored Sketcher::SketchObject on a planar face (v1.0 compatibility)"
        ),
        "Imprint QuickSketch": "Imprint QuickSketch",
        "Convert closed Sketcher edges into imprinted direct B-Rep faces on SketchPrint::Solid": (
            "Convert closed Sketcher edges into imprinted direct B-Rep faces on SketchPrint::Solid"
        ),
        "SketchPrint Preferences": "SketchPrint Preferences",
        "Configure slicer, tessellation, SketchUp navigation preset, and language": (
            "Configure slicer, tessellation, SketchUp navigation preset, and language"
        ),
        "Solid is valid and watertight (manifold).": "Solid is valid and watertight (manifold).",
        "Non-manifold geometry detected!": "Non-manifold geometry detected!",
        "Export completed successfully.": "Export completed successfully.",
        "No valid objects found to export.": "No valid objects found to export.",
        "Navigation Preset": "Navigation Preset",
        "FreeCAD Default": "FreeCAD Default",
        "SketchUp Navigation (Middle Orbit / Shift+Middle Pan / Wheel Zoom)": (
            "SketchUp Navigation (Middle Orbit / Shift+Middle Pan / Wheel Zoom)"
        ),
        "Slicer Profile": "Slicer Profile",
        "Custom Slicer Path": "Custom Slicer Path",
        "Default Export Format": "Default Export Format",
        "Linear Deflection (mm)": "Linear Deflection (mm)",
        "Angular Deflection (deg)": "Angular Deflection (deg)",
        "Validate Manifold Before Export": "Validate Manifold Before Export",
        "Export Visible Tags Only": "Export Visible Tags Only",
        "Language": "Language",
        "Material:": "Material:",
        "Balde de Tinta (B): clique em face ou grupo para aplicar material | Alt+clique = conta-gotas": (
            "Paint Bucket (B): click a face or group to apply material | Alt+click = eyedropper"
        ),
    },
}


def _normalize_locale(raw: Optional[str]) -> str:
    if not raw:
        return "en_US"
    cleaned = str(raw).strip().replace("-", "_")
    low = cleaned.lower()
    if low.startswith("pt") or "portuguese" in low or "portugu" in low:
        return "pt_BR"
    if low.startswith("en") or "english" in low:
        return "en_US"
    return "en_US"


def get_active_locale(preferences: Any = None) -> str:
    """Resolve active UI locale ('pt_BR' or 'en_US') from preferences, FreeCADGui, or system."""
    pref_lang = ""
    try:
        if preferences is None:
            from sketchprint.core.preferences import get_preferences

            preferences = get_preferences()
        pref_lang = str(preferences.get_string("language", "auto") or "auto").strip()
    except Exception:
        pref_lang = "auto"

    if pref_lang and pref_lang.lower() != "auto":
        return _normalize_locale(pref_lang)

    try:
        import FreeCAD  # type: ignore

        if getattr(FreeCAD, "GuiUp", False):
            import FreeCADGui  # type: ignore

            if hasattr(FreeCADGui, "getLocale"):
                return _normalize_locale(FreeCADGui.getLocale())
    except Exception:
        pass

    try:
        loc, _ = locale.getlocale()
        if loc:
            return _normalize_locale(loc)
    except Exception:
        pass

    return "en_US"


def translate_text(
    context: str,
    text: str,
    lang: Optional[str] = None,
    preferences: Any = None,
) -> str:
    """Translate text via Qt translator if installed, else fallback to bilingual catalog."""
    if lang is None:
        try:
            import FreeCAD  # type: ignore

            qt = getattr(FreeCAD, "Qt", None)
            if qt is not None and hasattr(qt, "translate"):
                qt_res = qt.translate(context, text)
                if qt_res and qt_res != text:
                    return str(qt_res)
        except Exception:
            pass

    target_lang = _normalize_locale(lang) if lang else get_active_locale(preferences=preferences)
    catalog = TRANSLATIONS.get(target_lang, TRANSLATIONS["en_US"])
    return catalog.get(text, text)


def get_translations_dir() -> pathlib.Path:
    """Return path to Resources/translations directory."""
    return ADDON_DIR / "Resources" / "translations"


def register_translations() -> bool:
    """Register Resources/translations with FreeCADGui when GUI is active."""
    tdir = get_translations_dir()
    if not tdir.is_dir():
        return False
    try:
        import FreeCAD  # type: ignore

        if not getattr(FreeCAD, "GuiUp", False):
            return False
        import FreeCADGui  # type: ignore

        if hasattr(FreeCADGui, "addLanguagePath"):
            FreeCADGui.addLanguagePath(str(tdir))
        if hasattr(FreeCADGui, "updateLocale"):
            FreeCADGui.updateLocale()
        return True
    except Exception:
        return False
