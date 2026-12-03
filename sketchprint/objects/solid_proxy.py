"""SketchPrint::Solid FeaturePython proxy and direct B-Rep helpers (headless, zero top-level GUI imports)."""

from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

from sketchprint import get_icon_path
from sketchprint.geometry.booleans import BooleanOp, BooleanResult, execute_boolean
from sketchprint.geometry.direct_transforms import (
    MoveCopyResult,
    RotateCopyResult,
    ScaleResult,
    move_subshape_in_solid,
    rotate_copy_shape,
    scale_shape,
)
from sketchprint.geometry.healing import HealResult, erase_edges_on_shape
from sketchprint.geometry.imprinting import (
    ImprintResult,
    imprint_edges_on_shape,
    offset_face_on_shape,
)
from sketchprint.geometry.push_pull_ops import PushPullResult, execute_push_pull
from sketchprint.geometry.sweep_fillet import (
    FilletChamferResult,
    SweepResult,
    execute_chamfer,
    execute_fillet,
    execute_follow_me,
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
        if not hasattr(obj, "SoftEdges"):
            obj.addProperty(
                "App::PropertyStringList",
                "SoftEdges",
                "SketchPrint",
                "Visual soft/hidden edge signatures (RF-014 Shift+Erase)",
            )
            obj.SoftEdges = []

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
        return get_icon_path("SP_Tree_Solid.svg")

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


def apply_push_pull_to_solid(
    obj: Any,
    face_index: int,
    distance: float,
    create_new_face: bool = False,
    tol: float = VERTEX_TOL,
) -> PushPullResult:
    """Apply RF-009 direct Push/Pull on a SketchPrint::Solid face."""
    SketchPrintSolidProxy.ensure_properties(obj)
    current_shape = getattr(obj, "Shape", None)
    mats = dict(getattr(obj, "FaceMaterials", {}) or {})
    result = execute_push_pull(
        current_shape,
        face_index=face_index,
        distance=distance,
        create_new_face=create_new_face,
        face_materials=mats,
        tol=tol,
    )
    update_solid_shape(obj, result.shape, face_mapping=result.face_mapping)
    return result


def apply_erase_to_solid(
    obj: Any,
    edge_indices: Sequence[int],
    soft_smooth: bool = False,
    tol: float = VERTEX_TOL,
) -> HealResult:
    """Apply RF-014 Eraser (coplanar healing or Shift soft/smooth edge marking)."""
    SketchPrintSolidProxy.ensure_properties(obj)
    current_shape = getattr(obj, "Shape", None)
    if soft_smooth:
        edges = list(getattr(current_shape, "Edges", []))
        soft_list = list(getattr(obj, "SoftEdges", []) or [])
        for ei in edge_indices:
            if ei < 0 or ei >= len(edges):
                raise IndexError(f"Edge index {ei} out of range")
            e = edges[ei]
            c = e.CenterOfMass
            sig = f"{round(c.x, 3)}:{round(c.y, 3)}:{round(c.z, 3)}:{round(e.Length, 3)}"
            if sig not in soft_list:
                soft_list.append(sig)
        obj.SoftEdges = soft_list
        faces = list(getattr(current_shape, "Faces", []))
        return HealResult(
            shape=current_shape,
            face_mapping={i: i for i in range(len(faces))},
            healed_faces_count=0,
            removed_faces_count=0,
            removed_edges_count=0,
        )

    mats = dict(getattr(obj, "FaceMaterials", {}) or {})
    result = erase_edges_on_shape(
        current_shape,
        edge_indices=edge_indices,
        face_materials=mats,
        tol=tol,
    )
    update_solid_shape(obj, result.shape, face_mapping=result.face_mapping)
    return result


def apply_move_copy_to_solid(
    obj: Any,
    delta: Any,
    copy: bool = False,
    array_mode: Optional[str] = None,
    count: int = 1,
    face_indices: Optional[Sequence[int]] = None,
    edge_indices: Optional[Sequence[int]] = None,
    tol: float = VERTEX_TOL,
) -> MoveCopyResult:
    """Apply RF-010 direct Move, Copy, or linear array (*N /N) on SketchPrint::Solid."""
    SketchPrintSolidProxy.ensure_properties(obj)
    current_shape = getattr(obj, "Shape", None)
    result = move_subshape_in_solid(
        current_shape,
        delta=delta,
        face_indices=face_indices,
        edge_indices=edge_indices,
        copy=copy,
        array_mode=array_mode,
        count=count,
        tol=tol,
    )
    update_solid_shape(obj, result.shape, face_mapping=result.face_mapping)
    return result


def apply_rotate_copy_to_solid(
    obj: Any,
    pivot: Any,
    axis: Any,
    angle_deg: float,
    copy: bool = False,
    array_mode: Optional[str] = None,
    count: int = 1,
    snap_step_deg: Optional[float] = None,
) -> RotateCopyResult:
    """Apply RF-011 rotation or radial array (*N /N) directly on SketchPrint::Solid."""
    SketchPrintSolidProxy.ensure_properties(obj)
    current_shape = getattr(obj, "Shape", None)
    result = rotate_copy_shape(
        current_shape,
        pivot=pivot,
        axis=axis,
        angle_deg=angle_deg,
        copy=copy,
        array_mode=array_mode,
        count=count,
        snap_step_deg=snap_step_deg,
    )
    update_solid_shape(obj, result.shape, face_mapping=result.face_mapping)
    return result


def apply_scale_to_solid(
    obj: Any,
    factors: Any = 1.0,
    pivot: Any = None,
    handle_coords: Optional[tuple] = None,
    from_center: bool = False,
    uniform: Optional[bool] = None,
    absolute_length_mm: Optional[float] = None,
) -> ScaleResult:
    """Apply RF-012 scale/mirror on SketchPrint::Solid or App::Link instance."""
    if getattr(obj, "TypeId", "") == "App::Link" or hasattr(obj, "LinkedObject"):
        if isinstance(factors, (tuple, list)):
            sx = float(factors[0])
            sy = float(factors[1]) if len(factors) > 1 else sx
            sz = float(factors[2]) if len(factors) > 2 else sx
        else:
            sx = sy = sz = float(factors)
        import FreeCAD  # type: ignore

        if hasattr(obj, "ScaleVector"):
            obj.ScaleVector = FreeCAD.Vector(sx, sy, sz)
        elif hasattr(obj, "Scale"):
            obj.Scale = sx
        return ScaleResult(
            shape=getattr(obj, "Shape", None),
            factors=(sx, sy, sz),
            pivot=(0.0, 0.0, 0.0),
            mirrored=(sx < 0 or sy < 0 or sz < 0),
        )

    SketchPrintSolidProxy.ensure_properties(obj)
    current_shape = getattr(obj, "Shape", None)
    result = scale_shape(
        current_shape,
        factors=factors,
        pivot=pivot,
        handle_coords=handle_coords,
        from_center=from_center,
        uniform=uniform,
        absolute_length_mm=absolute_length_mm,
    )
    update_solid_shape(obj, result.shape)
    return result


def apply_follow_me_to_solid(
    obj: Any,
    profile_face_or_wire: Any,
    path_edges_or_wire: Any,
    tol: float = VERTEX_TOL,
) -> SweepResult:
    """Apply RF-013 Follow Me sweep and store resulting closed solid on SketchPrint::Solid."""
    SketchPrintSolidProxy.ensure_properties(obj)
    result = execute_follow_me(profile_face_or_wire, path_edges_or_wire, tol=tol)
    update_solid_shape(obj, result.shape)
    return result


def apply_fillet_to_solid(
    obj: Any,
    edge_indices: Sequence[int],
    radius: float,
    tol: float = VERTEX_TOL,
) -> FilletChamferResult:
    """Apply RF-015 direct B-Rep fillet on SketchPrint::Solid."""
    SketchPrintSolidProxy.ensure_properties(obj)
    current_shape = getattr(obj, "Shape", None)
    result = execute_fillet(current_shape, edge_indices=edge_indices, radius=radius, tol=tol)
    update_solid_shape(obj, result.shape, face_mapping=result.face_mapping)
    return result


def apply_chamfer_to_solid(
    obj: Any,
    edge_indices: Sequence[int],
    distance: float,
    tol: float = VERTEX_TOL,
) -> FilletChamferResult:
    """Apply RF-015 direct B-Rep chamfer on SketchPrint::Solid."""
    SketchPrintSolidProxy.ensure_properties(obj)
    current_shape = getattr(obj, "Shape", None)
    result = execute_chamfer(current_shape, edge_indices=edge_indices, distance=distance, tol=tol)
    update_solid_shape(obj, result.shape, face_mapping=result.face_mapping)
    return result


def apply_boolean_on_objects(
    doc: Any,
    obj_a: Any,
    obj_b: Any,
    operation: str | BooleanOp,
    keep_tool: bool = False,
    tol: float = VERTEX_TOL,
) -> BooleanResult:
    """Apply RF-016 boolean operation on two document objects after manifold check."""
    res = execute_boolean(
        getattr(obj_a, "Shape", None),
        getattr(obj_b, "Shape", None),
        operation=operation,
        keep_tool=keep_tool,
        tol=tol,
        name_a=getattr(obj_a, "Name", "Target"),
        name_b=getattr(obj_b, "Name", "Tool"),
    )
    if is_sketchprint_solid(obj_a):
        update_solid_shape(obj_a, res.shape, face_mapping=res.face_mapping)
    else:
        obj_a.Shape = res.shape

    if not res.kept_tool and doc is not None and obj_b is not None:
        try:
            doc.removeObject(obj_b.Name)
        except Exception:
            pass
    return res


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
