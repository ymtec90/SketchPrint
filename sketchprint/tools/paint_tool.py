"""RF-022 Paint Bucket / Materials (B) and RF-020 Group/Component organization commands."""

from __future__ import annotations

from typing import Any, Dict, Optional

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.objects.component_proxy import (
    explode_component,
    is_component_instance,
    make_component,
    make_unique,
)
from sketchprint.objects.group_proxy import explode_group, is_sketchprint_group, make_group
from sketchprint.objects.solid_proxy import SketchPrintSolidProxy, is_sketchprint_solid
from sketchprint.tools.base_tool import InteractiveTool

MATERIAL_PRESETS: Dict[str, Dict[str, Any]] = {
    "PLA_Branco": {"category": "Impressao 3D", "hex": "#F5F5F5", "rgb": (0.96, 0.96, 0.96), "alpha": 1.0},
    "PLA_Azul": {"category": "Impressao 3D", "hex": "#1E88E5", "rgb": (0.12, 0.53, 0.90), "alpha": 1.0},
    "PETG_Laranja": {"category": "Impressao 3D", "hex": "#FB8C00", "rgb": (0.98, 0.55, 0.00), "alpha": 1.0},
    "Carvalho": {"category": "Marcenaria", "hex": "#A17148", "rgb": (0.63, 0.44, 0.28), "alpha": 1.0},
    "MDF_Branco": {"category": "Marcenaria", "hex": "#FAFAFA", "rgb": (0.98, 0.98, 0.98), "alpha": 1.0},
    "Concreto": {"category": "Arquitetura", "hex": "#9E9E9E", "rgb": (0.62, 0.62, 0.62), "alpha": 1.0},
    "Vidro": {"category": "Arquitetura", "hex": "#81D4FA", "rgb": (0.51, 0.83, 0.98), "alpha": 0.35},
    "Aluminio": {"category": "Mecanica", "hex": "#B0BEC5", "rgb": (0.69, 0.75, 0.77), "alpha": 1.0},
    "Aco": {"category": "Mecanica", "hex": "#607D8B", "rgb": (0.38, 0.49, 0.55), "alpha": 1.0},
}


def resolve_material_rgba(material_key: str) -> tuple[float, float, float, float]:
    """Resolve preset key or '#RRGGBB' hex string into normalized (r, g, b, a)."""
    preset = MATERIAL_PRESETS.get(material_key)
    if preset is not None:
        r, g, b = preset["rgb"]
        return (float(r), float(g), float(b), float(preset["alpha"]))
    if isinstance(material_key, str) and material_key.startswith("#") and len(material_key) in (7, 9):
        h = material_key.lstrip("#")
        r = int(h[0:2], 16) / 255.0
        g = int(h[2:4], 16) / 255.0
        b = int(h[4:6], 16) / 255.0
        a = int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0
        return (r, g, b, a)
    return (0.8, 0.8, 0.8, 1.0)


def resolve_face_material(obj: Any, face_index: int, parent_override: str = "") -> str:
    """Resolve effective material of face_index honoring per-face paint before parent override."""
    mats = dict(getattr(obj, "FaceMaterials", {}) or {})
    per_face = mats.get(str(face_index))
    if per_face:
        return str(per_face)
    override = getattr(obj, "MaterialOverride", "") or parent_override
    return str(override or "")


def _sync_gui_diffuse_colors(solid: Any) -> None:
    vobj = getattr(solid, "ViewObject", None)
    shape = getattr(solid, "Shape", None)
    if vobj is None or shape is None or shape.isNull():
        return
    try:
        mats = dict(getattr(solid, "FaceMaterials", {}) or {})
        face_count = len(shape.Faces)
        if face_count == 0 or not hasattr(vobj, "DiffuseColor"):
            return
        colors = []
        for idx in range(face_count):
            mkey = mats.get(str(idx), "")
            if mkey:
                colors.append(resolve_material_rgba(mkey))
            else:
                colors.append((0.8, 0.8, 0.8, 1.0))
        vobj.DiffuseColor = colors
    except Exception:
        pass


class PaintBucketTool(InteractiveTool):
    """RF-022 Paint Bucket & Alt-Eyedropper tool (B)."""

    tool_id = "paint"
    transaction_name = "SketchPrint Paint"
    vcb_label = translate("SketchPrint", "Material:")
    vcb_mode = None
    accepts_vcb = False
    status_hint = translate(
        "SketchPrint",
        "Balde de Tinta (B): clique em face ou grupo para aplicar material | Alt+clique = conta-gotas",
    )

    def __init__(self, active_material: str = "PLA_Branco", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.active_material: str = active_material

    def set_material(self, material_key: str) -> None:
        self.active_material = str(material_key)
        self._notify_vcb(self.vcb_label, self.active_material)

    def paint_face(
        self,
        solid: Any,
        face_index: int,
        material_key: Optional[str] = None,
    ) -> str:
        """Apply material to an individual face index on SketchPrint::Solid."""
        mat = str(material_key or self.active_material)
        SketchPrintSolidProxy.ensure_properties(solid)
        shape = getattr(solid, "Shape", None)
        if shape is None or shape.isNull():
            raise ValueError("Solid has no faces to paint")
        faces = list(shape.Faces)
        if face_index < 0 or face_index >= len(faces):
            raise IndexError(f"Face index {face_index} out of range")

        with self.tx_manager.transaction(self.doc, "SketchPrint Paint Face"):
            mats = dict(getattr(solid, "FaceMaterials", {}) or {})
            mats[str(face_index)] = mat
            solid.FaceMaterials = mats
            _sync_gui_diffuse_colors(solid)
        return mat

    def paint_object(
        self,
        obj: Any,
        material_key: Optional[str] = None,
    ) -> str:
        """Apply material override to Group/ComponentInstance or all faces of Solid."""
        mat = str(material_key or self.active_material)
        with self.tx_manager.transaction(self.doc, "SketchPrint Paint Object"):
            if is_sketchprint_group(obj) or is_component_instance(obj):
                if not hasattr(obj, "MaterialOverride"):
                    obj.addProperty("App::PropertyString", "MaterialOverride", "SketchPrint", "")
                obj.MaterialOverride = mat
            elif is_sketchprint_solid(obj):
                SketchPrintSolidProxy.ensure_properties(obj)
                shape = getattr(obj, "Shape", None)
                if shape is not None and not shape.isNull():
                    mats = dict(getattr(obj, "FaceMaterials", {}) or {})
                    for idx in range(len(shape.Faces)):
                        mats[str(idx)] = mat
                    obj.FaceMaterials = mats
                    _sync_gui_diffuse_colors(obj)
            else:
                raise ValueError(f"Cannot paint unsupported object {obj!r}")
        return mat

    def eyedropper_pick(
        self,
        obj: Any,
        face_index: Optional[int] = None,
        parent_override: str = "",
    ) -> str:
        """Alt+click: sample material from face or container and make it active."""
        if face_index is not None and is_sketchprint_solid(obj):
            sampled = resolve_face_material(obj, face_index, parent_override=parent_override)
        elif hasattr(obj, "MaterialOverride") and getattr(obj, "MaterialOverride"):
            sampled = str(obj.MaterialOverride)
        elif face_index is not None:
            sampled = resolve_face_material(obj, face_index, parent_override=parent_override)
        else:
            sampled = ""
        if sampled:
            self.set_material(sampled)
        return sampled


class PaintBucketCommand:
    """FreeCAD GUI command registering SketchPrint_PaintBucket (RF-022)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_PaintBucket.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Balde de Tinta"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Aplicar material/cor por face ou grupo/componente (B | Alt = conta-gotas)",
            ),
            "Accel": "B",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("paint")


class MakeGroupCommand:
    """FreeCAD GUI command registering SketchPrint_MakeGroup (RF-020)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_MakeGroup.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Criar Grupo"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Encapsular geometria selecionada em um SketchPrint::Group isolado",
            ),
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        try:
            import FreeCAD  # type: ignore
            import FreeCADGui  # type: ignore

            doc = FreeCAD.ActiveDocument
            sel = FreeCADGui.Selection.getSelection() if doc is not None else []
            if doc is not None and sel:
                make_group(doc, sel)
                doc.recompute()
        except Exception:
            pass


class MakeComponentCommand:
    """FreeCAD GUI command registering SketchPrint_MakeComponent (RF-020, G)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_MakeComponent.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Criar Componente"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Converter selecao em ComponentDef + instancia App::Link sincronizada (G)",
            ),
            "Accel": "G",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        try:
            import FreeCAD  # type: ignore
            import FreeCADGui  # type: ignore

            doc = FreeCAD.ActiveDocument
            sel = FreeCADGui.Selection.getSelection() if doc is not None else []
            if doc is not None and sel:
                make_component(doc, sel[0], component_name=f"Comp_{sel[0].Name}")
                doc.recompute()
        except Exception:
            pass


class MakeUniqueCommand:
    """FreeCAD GUI command registering SketchPrint_MakeUnique (RF-020)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_MakeUnique.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Tornar Unico"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Desvincular instancia selecionada criando definicao independente",
            ),
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        try:
            import FreeCAD  # type: ignore
            import FreeCADGui  # type: ignore

            doc = FreeCAD.ActiveDocument
            sel = FreeCADGui.Selection.getSelection() if doc is not None else []
            if doc is not None and sel and is_component_instance(sel[0]):
                make_unique(doc, sel[0])
                doc.recompute()
        except Exception:
            pass


class ExplodeCommand:
    """FreeCAD GUI command registering SketchPrint_Explode (RF-020)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_Explode.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Desassociar / Explodir"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Dissolver Grupo ou Componente no contexto pai com imprinting",
            ),
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        try:
            import FreeCAD  # type: ignore
            import FreeCADGui  # type: ignore

            doc = FreeCAD.ActiveDocument
            sel = FreeCADGui.Selection.getSelection() if doc is not None else []
            if doc is not None and sel:
                target = sel[0]
                if is_sketchprint_group(target):
                    explode_group(doc, target)
                elif is_component_instance(target):
                    explode_component(doc, target)
                doc.recompute()
        except Exception:
            pass
