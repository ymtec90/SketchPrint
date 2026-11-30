"""SketchPrint::Solid FeaturePython proxy and direct B-Rep helpers (headless, zero top-level GUI imports)."""

from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

from sketchprint import get_icon_path
from sketchprint.geometry.imprinting import (
    ImprintResult,
    imprint_edges_on_shape,
    offset_face_on_shape,
)
from sketchprint.geometry.tolerances import VERTEX_TOL


class SketchPrintSolidProxy:
    """FeaturePython proxy storing sticky/direct B-Rep geometry in .Shape."""

    def __init__(self, obj: Any) -> None:
        obj.Proxy = self
        self.ensure_properties(obj)

    @staticmethod
    def ensure_properties(obj: Any) -> None:
        if not hasattr(obj, "SketchPrintType"):
            obj.addProperty(
                "App::PropertyString",
                "SketchPrintType",
                "SketchPrint",
                "Logical SketchPrint entity type",
            )
            obj.SketchPrintType = "Solid"
        if not hasattr(obj, "Tag"):
            obj.addProperty(
                "App::PropertyString",
                "Tag",
                "SketchPrint",
                "Organizational visibility tag",
            )
            obj.Tag = "Untagged"
        if not hasattr(obj, "FaceMaterials"):
            obj.addProperty(
                "App::PropertyMap",
                "FaceMaterials",
                "SketchPrint",
                "Mapping of face index string -> material/color key",
            )
            obj.FaceMaterials = {}

    def onDocumentRestored(self, obj: Any) -> None:
        self.ensure_properties(obj)

    def execute(self, obj: Any) -> None:
        """Preserve direct B-Rep .Shape without parametric recompute overwrite."""
        pass

    def dumps(self) -> None:
        return None

    def loads(self, state: Any) -> None:
        return None


class ViewProviderSketchPrintSolid:
    """ViewProvider for SketchPrint::Solid attached only when FreeCAD GUI is running."""

    def __init__(self, vobj: Any) -> None:
        vobj.Proxy = self

    def attach(self, vobj: Any) -> None:
        self.vobj = vobj

    def getIcon(self) -> str:
        return get_icon_path("SketchPrint.svg")

    def dumps(self) -> None:
        return None

    def loads(self, state: Any) -> None:
        return None


def is_sketchprint_solid(obj: Any) -> bool:
    """Return True if obj is a SketchPrint::Solid FeaturePython object."""
    return (
        obj is not None
        and getattr(obj, "SketchPrintType", None) == "Solid"
    )


def create_sketchprint_solid(
    doc: Any,
    name: str = "SketchPrintSolid",
    shape: Any = None,
    tag: str = "Untagged",
) -> Any:
    """Create a new Part::FeaturePython backed by SketchPrintSolidProxy."""
    if doc is None:
        raise ValueError("FreeCAD Document cannot be None")
    obj = doc.addObject("Part::FeaturePython", name)
    SketchPrintSolidProxy(obj)
    obj.Tag = str(tag)
    if shape is not None:
        obj.Shape = shape

    try:
        import FreeCAD  # type: ignore

        if getattr(FreeCAD, "GuiUp", False) and getattr(obj, "ViewObject", None) is not None:
            ViewProviderSketchPrintSolid(obj.ViewObject)
    except Exception:
        pass
    return obj


def get_or_create_active_solid(doc: Any, name: str = "SketchPrint_Context") -> Any:
    """Return the first SketchPrint::Solid in doc or create a new one."""
    if doc is None:
        raise ValueError("FreeCAD Document cannot be None")
    for obj in getattr(doc, "Objects", []):
        if is_sketchprint_solid(obj):
            return obj
    return create_sketchprint_solid(doc, name=name)


def remap_face_materials(
    old_materials: Optional[Dict[str, str]],
    face_mapping: Optional[Dict[int, int]],
) -> Dict[str, str]:
    """Propagate per-face materials using new_face_idx -> old_face_idx mapping."""
    if not old_materials or not face_mapping:
        return {}
    remapped: Dict[str, str] = {}
    for new_idx, old_idx in face_mapping.items():
        mat = old_materials.get(str(old_idx))
        if mat is not None:
            remapped[str(new_idx)] = str(mat)
    return remapped


def update_solid_shape(
    obj: Any,
    new_shape: Any,
    face_mapping: Optional[Dict[int, int]] = None,
) -> None:
    """Assign a new Part.Shape onto a SketchPrint::Solid and propagate FaceMaterials."""
    SketchPrintSolidProxy.ensure_properties(obj)
    old_mats = dict(getattr(obj, "FaceMaterials", {}) or {})
    obj.Shape = new_shape
    if face_mapping is not None and old_mats:
        obj.FaceMaterials = remap_face_materials(old_mats, face_mapping)


def apply_edges_to_solid(
    obj: Any,
    new_edges: Sequence[Any],
    tol: float = VERTEX_TOL,
) -> ImprintResult:
    """Imprint new edges onto a SketchPrint::Solid and update Shape + FaceMaterials."""
    current_shape = getattr(obj, "Shape", None)
    result = imprint_edges_on_shape(current_shape, new_edges, tol=tol)
    update_solid_shape(obj, result.shape, face_mapping=result.face_mapping)
    return result


def apply_offset_to_solid(
    obj: Any,
    face_index: int,
    distance: float,
    inward: bool = True,
    tol: float = VERTEX_TOL,
) -> ImprintResult:
    """Apply RF-008 offset on a face of a SketchPrint::Solid and update Shape + FaceMaterials."""
    current_shape = getattr(obj, "Shape", None)
    result = offset_face_on_shape(
        current_shape,
        face_index=face_index,
        distance=distance,
        inward=inward,
        tol=tol,
    )
    update_solid_shape(obj, result.shape, face_mapping=result.face_mapping)
    return result


def convert_legacy_shape_to_solid(
    doc: Any,
    source_obj: Any,
    hide_original: bool = True,
) -> Any:
    """Non-destructively wrap a legacy Part::Feature/Body shape into SketchPrint::Solid."""
    if is_sketchprint_solid(source_obj):
        return source_obj
    shape = getattr(source_obj, "Shape", None)
    if shape is None or shape.isNull():
        raise ValueError("Source object has no valid Shape to convert")
    new_name = f"{getattr(source_obj, 'Name', 'Object')}_SketchPrint"
    solid = create_sketchprint_solid(doc, name=new_name, shape=shape.copy())
    if hide_original and getattr(source_obj, "ViewObject", None) is not None:
        try:
            source_obj.ViewObject.Visibility = False
        except Exception:
            pass
    return solid
