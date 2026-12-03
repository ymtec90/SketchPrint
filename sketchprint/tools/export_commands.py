"""Manufacturing & manifold validation FreeCADGui commands (RF-023)."""

from __future__ import annotations

from typing import Any, List, Optional

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.core.preferences import get_preferences
from sketchprint.export.exporter import (
    ExportOptions,
    collect_export_targets,
    export_objects,
    export_to_slicer,
)
from sketchprint.geometry.manifold_check import validate_objects_manifold
from sketchprint.viewport.overlay_manager import OverlayManager

_MANIFOLD_OVERLAY: Optional[OverlayManager] = None


def _get_manifold_overlay() -> OverlayManager:
    global _MANIFOLD_OVERLAY
    if _MANIFOLD_OVERLAY is None:
        _MANIFOLD_OVERLAY = OverlayManager()
    return _MANIFOLD_OVERLAY


def _highlight_open_edges_in_viewport(open_edges: List[Any]) -> None:
    try:
        import FreeCAD  # type: ignore

        if not getattr(FreeCAD, "GuiUp", False):
            return
        overlay = _get_manifold_overlay()
        overlay.detach()
        if open_edges and overlay.attach():
            overlay.highlight_open_edges(open_edges, color_hex="#FF3D00", line_width=3.5)
    except Exception:
        pass


def _current_selection() -> List[Any]:
    try:
        import FreeCADGui  # type: ignore

        return list(FreeCADGui.Selection.getSelection() or [])
    except Exception:
        return []


def _options_from_prefs(fmt_override: Optional[str] = None) -> ExportOptions:
    prefs = get_preferences()
    return ExportOptions(
        format=fmt_override or prefs.get_string("export_format", "3mf"),
        linear_deflection=prefs.get_float("linear_deflection", 0.05),
        angular_deflection_deg=prefs.get_float("angular_deflection", 10.0),
        visible_only=prefs.get_bool("export_visible_only", True),
        validate_manifold=prefs.get_bool("validate_manifold_before_export", True),
    )


class ExportToSlicerCommand:
    """One-click manifold validation + export + async slicer launch (RF-023)."""

    def GetResources(self) -> dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_ExportSlicer.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Export to Slicer"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Validate manifold and send selected/visible solids directly to configured slicer",
            ),
            "CmdType": "ForEdit",
        }

    def IsActive(self) -> bool:
        import FreeCAD  # type: ignore

        return FreeCAD.ActiveDocument is not None

    def Activated(self) -> None:
        import FreeCAD  # type: ignore

        doc = FreeCAD.ActiveDocument
        if doc is None:
            FreeCAD.Console.PrintError("SketchPrint: Nenhum documento ativo para exportacao.\n")
            return

        prefs = get_preferences()
        opts = _options_from_prefs()
        sel = _current_selection()
        exp_res, launch_res = export_to_slicer(
            doc,
            selection=sel or None,
            options=opts,
            slicer_profile=prefs.get_string("slicer_profile", "auto"),
            custom_slicer_path=prefs.get_string("custom_slicer_path", ""),
        )
        if not exp_res.success:
            _highlight_open_edges_in_viewport(exp_res.open_edges)
            FreeCAD.Console.PrintError(f"SketchPrint: {exp_res.message}\n")
            return

        _highlight_open_edges_in_viewport([])
        FreeCAD.Console.PrintMessage(f"SketchPrint: {exp_res.message}\n")
        if launch_res is not None:
            if launch_res.launched:
                FreeCAD.Console.PrintMessage(f"SketchPrint: {launch_res.message}\n")
            else:
                FreeCAD.Console.PrintWarning(f"SketchPrint: {launch_res.message}\n")


class ExportFileCommand:
    """Export selected or visible objects to 3MF, Binary STL, or STEP (RF-023)."""

    def GetResources(self) -> dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_ExportFile.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Export 3MF / STL / STEP"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Export selected or visible models as 3MF, Binary STL, or analytic STEP",
            ),
            "CmdType": "ForEdit",
        }

    def IsActive(self) -> bool:
        import FreeCAD  # type: ignore

        return FreeCAD.ActiveDocument is not None

    def Activated(self) -> None:
        import FreeCAD  # type: ignore
        import FreeCADGui  # type: ignore
        from PySide6 import QtWidgets  # type: ignore

        doc = FreeCAD.ActiveDocument
        if doc is None:
            return
        mw = FreeCADGui.getMainWindow() if hasattr(FreeCADGui, "getMainWindow") else None
        path, selected_filter = QtWidgets.QFileDialog.getSaveFileName(
            mw,
            translate("SketchPrint", "Export 3MF / STL / STEP"),
            f"{doc.Name or 'model'}.3mf",
            "3MF (*.3mf);;Binary STL (*.stl);;STEP (*.step *.stp)",
        )
        if not path:
            return

        low = path.lower()
        if low.endswith(".stl"):
            fmt = "stl"
        elif low.endswith(".step") or low.endswith(".stp"):
            fmt = "step"
        elif "stl" in (selected_filter or "").lower():
            fmt = "stl"
            path = f"{path}.stl"
        elif "step" in (selected_filter or "").lower():
            fmt = "step"
            path = f"{path}.step"
        else:
            fmt = "3mf"
            if not low.endswith(".3mf"):
                path = f"{path}.3mf"

        opts = _options_from_prefs(fmt_override=fmt)
        res = export_objects(doc, path, options=opts, selection=_current_selection() or None)
        if not res.success:
            _highlight_open_edges_in_viewport(res.open_edges)
            FreeCAD.Console.PrintError(f"SketchPrint: {res.message}\n")
        else:
            _highlight_open_edges_in_viewport([])
            FreeCAD.Console.PrintMessage(f"SketchPrint: {res.message}\n")


class ValidateManifoldCommand:
    """Validate watertight manifold integrity and highlight open edges on viewport (RF-023)."""

    def GetResources(self) -> dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_ValidateManifold.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Validate Solid (Manifold)"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Check selected or visible objects for closed watertight manifold geometry",
            ),
            "CmdType": "ForEdit",
        }

    def IsActive(self) -> bool:
        import FreeCAD  # type: ignore

        return FreeCAD.ActiveDocument is not None

    def Activated(self) -> None:
        import FreeCAD  # type: ignore

        doc = FreeCAD.ActiveDocument
        if doc is None:
            return
        targets = collect_export_targets(
            doc,
            selection=_current_selection() or None,
            visible_only=get_preferences().get_bool("export_visible_only", True),
        )
        if not targets:
            FreeCAD.Console.PrintWarning(
                translate("SketchPrint", "No valid objects found to export.") + "\n"
            )
            return

        reports = validate_objects_manifold(targets)
        open_edges: List[Any] = []
        failed_msgs: List[str] = []
        for rep in reports:
            if not rep.report.is_manifold:
                open_edges.extend(rep.report.open_edges)
                failed_msgs.append(f"{rep.object_label}: {', '.join(rep.report.issues)}")

        if open_edges or failed_msgs:
            _highlight_open_edges_in_viewport(open_edges)
            FreeCAD.Console.PrintWarning(
                translate("SketchPrint", "Non-manifold geometry detected!")
                + " "
                + "; ".join(failed_msgs)
                + "\n"
            )
        else:
            _highlight_open_edges_in_viewport([])
            FreeCAD.Console.PrintMessage(
                translate("SketchPrint", "Solid is valid and watertight (manifold).") + "\n"
            )
