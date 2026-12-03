"""RF-024 QuickSketch bridge (v1.0 Sketcher compatibility + direct B-Rep imprinting)."""

from __future__ import annotations

from typing import Any, Optional, Tuple

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path
from sketchprint.core.transactions import TransactionManager
from sketchprint.geometry.face_utils import is_planar_face as _geom_is_planar_face
from sketchprint.geometry.imprinting import ImprintResult
from sketchprint.objects.solid_proxy import (
    apply_edges_to_solid,
    get_or_create_active_solid,
    is_sketchprint_solid,
)


def is_planar_face(sub_obj: Any) -> bool:
    """Return True strictly when sub_obj is a planar Part.Face."""
    if sub_obj is None:
        return False
    try:
        import Part  # type: ignore

        if not isinstance(sub_obj, Part.Face):
            return False
    except Exception:
        if not hasattr(sub_obj, "Surface"):
            return False
    return _geom_is_planar_face(sub_obj)


def create_quick_sketch(
    doc: Any,
    target_obj: Any = None,
    target_face_name: Optional[str] = None,
    name: str = "QuickSketch",
) -> Any:
    """Create a Sketcher::SketchObject mapped FlatFace to target planar face or XY."""
    if doc is None:
        raise ValueError("FreeCAD Document cannot be None")

    sketch = doc.addObject("Sketcher::SketchObject", name)
    if target_obj is not None and target_face_name:
        sketch.AttachmentSupport = [(target_obj, target_face_name)]
        sketch.MapMode = "FlatFace"
    else:
        sketch.MapMode = "Deactivated"

    doc.recompute()
    return sketch


def _resolve_target_solid(doc: Any, sketch: Any, target_solid: Any = None) -> Any:
    if target_solid is not None:
        return target_solid
    support = getattr(sketch, "AttachmentSupport", None)
    if support:
        try:
            base = support[0][0]
            if is_sketchprint_solid(base):
                return base
        except (IndexError, TypeError, KeyError):
            pass
    return get_or_create_active_solid(doc)


def imprint_sketch_into_solid(
    doc: Any,
    sketch: Any,
    target_solid: Any = None,
    hide_sketch: bool = True,
) -> ImprintResult:
    """Convert Sketcher::SketchObject edges into imprinted direct B-Rep faces on SketchPrint::Solid."""
    if doc is None:
        raise ValueError("FreeCAD Document cannot be None")
    if sketch is None:
        raise ValueError("Sketch cannot be None")

    shape = getattr(sketch, "Shape", None)
    if shape is None or shape.isNull() or not getattr(shape, "Edges", None):
        doc.recompute()
        shape = getattr(sketch, "Shape", None)
    edges = [e.copy() for e in list(getattr(shape, "Edges", []) or [])]
    if not edges:
        raise ValueError("Sketch contains no edges to imprint")

    solid = _resolve_target_solid(doc, sketch, target_solid=target_solid)
    tx = TransactionManager()
    with tx.transaction(doc, "SketchPrint QuickSketch Imprint"):
        res = apply_edges_to_solid(solid, edges)
        if hide_sketch and getattr(sketch, "ViewObject", None) is not None:
            try:
                sketch.ViewObject.Visibility = False
            except Exception:
                pass
        doc.recompute()
    return res


def _find_selected_planar_face() -> Tuple[Any, Optional[str]]:
    try:
        import FreeCADGui  # type: ignore

        for sel_info in FreeCADGui.Selection.getSelectionEx() or []:
            obj = sel_info.Object
            for name, sub in zip(sel_info.SubElementNames, sel_info.SubObjects):
                if str(name).startswith("Face") and is_planar_face(sub):
                    return obj, str(name)
    except Exception:
        pass
    return None, None


class QuickSketchCommand:
    """Attach a Sketcher::SketchObject (FlatFace) to a planar face and enter edit mode."""

    def GetResources(self) -> dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_QuickSketch.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "QuickSketch (Bridge)"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Create an anchored Sketcher::SketchObject on a planar face (v1.0 compatibility)",
            ),
            "CmdType": "ForEdit",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        import FreeCAD  # type: ignore
        import FreeCADGui  # type: ignore

        doc = FreeCAD.ActiveDocument
        if doc is None:
            doc = FreeCAD.newDocument("SketchPrint_Doc")

        target_obj, target_face_name = _find_selected_planar_face()
        sketch = create_quick_sketch(doc, target_obj=target_obj, target_face_name=target_face_name)

        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(sketch)
        if FreeCADGui.activeDocument() is not None:
            FreeCADGui.activeDocument().setEdit(sketch.Name)


class ImprintQuickSketchCommand:
    """Imprint edges from a selected Sketcher::SketchObject onto SketchPrint::Solid."""

    def GetResources(self) -> dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_ImprintQuickSketch.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Imprint QuickSketch"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Convert closed Sketcher edges into imprinted direct B-Rep faces on SketchPrint::Solid",
            ),
            "CmdType": "ForEdit",
        }

    def IsActive(self) -> bool:
        import FreeCAD  # type: ignore

        return FreeCAD.ActiveDocument is not None

    def Activated(self) -> None:
        import FreeCAD  # type: ignore
        import FreeCADGui  # type: ignore

        doc = FreeCAD.ActiveDocument
        if doc is None:
            return

        sketch = None
        for obj in FreeCADGui.Selection.getSelection() or []:
            if hasattr(obj, "isDerivedFrom") and obj.isDerivedFrom("Sketcher::SketchObject"):
                sketch = obj
                break
        if sketch is None:
            FreeCAD.Console.PrintWarning(
                "SketchPrint: Selecione um Sketcher::SketchObject para imprimir no solido.\n"
            )
            return

        try:
            res = imprint_sketch_into_solid(doc, sketch)
            FreeCAD.Console.PrintMessage(
                f"SketchPrint: QuickSketch impresso ({len(res.faces_added)} nova(s) face(s)).\n"
            )
        except Exception as exc:
            FreeCAD.Console.PrintError(f"SketchPrint: falha ao imprimir QuickSketch ({exc})\n")
