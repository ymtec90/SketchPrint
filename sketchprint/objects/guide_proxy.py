"""Construction entities (GuideLine, GuidePoint, Dimension3D) excluded from B-Rep export."""

from __future__ import annotations

import math
from typing import Any, Optional, Tuple

from sketchprint import get_icon_path
from sketchprint.core.units_helper import format_length

CONSTRUCTION_TYPES = {"GuideLine", "GuidePoint", "Dimension3D"}


def _freecad() -> Any:
    import FreeCAD  # type: ignore

    return FreeCAD


def _vec(v: Any) -> Any:
    FreeCAD = _freecad()
    if hasattr(v, "x") and hasattr(v, "y") and hasattr(v, "z"):
        return FreeCAD.Vector(float(v.x), float(v.y), float(v.z))
    return FreeCAD.Vector(float(v[0]), float(v[1]), float(v[2]))


def is_construction_entity(obj: Any) -> bool:
    """Return True if obj is a SketchPrint GuideLine, GuidePoint, or Dimension3D."""
    return obj is not None and getattr(obj, "SketchPrintType", None) in CONSTRUCTION_TYPES


class _BaseConstructionProxy:
    def execute(self, obj: Any) -> None:
        pass

    def dumps(self) -> None:
        return None

    def loads(self, state: Any) -> None:
        return None


class GuideLineProxy(_BaseConstructionProxy):
    """Infinite construction line entity (App::FeaturePython)."""

    def __init__(self, obj: Any) -> None:
        obj.Proxy = self
        self.ensure_properties(obj)

    @staticmethod
    def ensure_properties(obj: Any) -> None:
        if not hasattr(obj, "SketchPrintType"):
            obj.addProperty("App::PropertyString", "SketchPrintType", "SketchPrint", "Entity type")
            obj.SketchPrintType = "GuideLine"
        if not hasattr(obj, "Origin"):
            obj.addProperty("App::PropertyVector", "Origin", "SketchPrint", "Guide origin point")
        if not hasattr(obj, "Direction"):
            obj.addProperty("App::PropertyVector", "Direction", "SketchPrint", "Unit direction vector")
        if not hasattr(obj, "Tag"):
            obj.addProperty("App::PropertyString", "Tag", "SketchPrint", "Visibility tag")
            obj.Tag = "Untagged"

    def onDocumentRestored(self, obj: Any) -> None:
        self.ensure_properties(obj)


class GuidePointProxy(_BaseConstructionProxy):
    """Construction point + dashed tail entity (App::FeaturePython)."""

    def __init__(self, obj: Any) -> None:
        obj.Proxy = self
        self.ensure_properties(obj)

    @staticmethod
    def ensure_properties(obj: Any) -> None:
        if not hasattr(obj, "SketchPrintType"):
            obj.addProperty("App::PropertyString", "SketchPrintType", "SketchPrint", "Entity type")
            obj.SketchPrintType = "GuidePoint"
        if not hasattr(obj, "Position"):
            obj.addProperty("App::PropertyVector", "Position", "SketchPrint", "Guide point position")
        if not hasattr(obj, "Origin"):
            obj.addProperty("App::PropertyVector", "Origin", "SketchPrint", "Reference origin point")
        if not hasattr(obj, "Tag"):
            obj.addProperty("App::PropertyString", "Tag", "SketchPrint", "Visibility tag")
            obj.Tag = "Untagged"

    def onDocumentRestored(self, obj: Any) -> None:
        self.ensure_properties(obj)


class Dimension3DProxy(_BaseConstructionProxy):
    """3D linear/radial/diameter dimension annotation (App::FeaturePython)."""

    def __init__(self, obj: Any) -> None:
        obj.Proxy = self
        self.ensure_properties(obj)

    @staticmethod
    def ensure_properties(obj: Any) -> None:
        if not hasattr(obj, "SketchPrintType"):
            obj.addProperty("App::PropertyString", "SketchPrintType", "SketchPrint", "Entity type")
            obj.SketchPrintType = "Dimension3D"
        if not hasattr(obj, "DimKind"):
            obj.addProperty("App::PropertyString", "DimKind", "SketchPrint", "linear|radius|diameter")
            obj.DimKind = "linear"
        if not hasattr(obj, "StartPoint"):
            obj.addProperty("App::PropertyVector", "StartPoint", "SketchPrint", "Start point")
        if not hasattr(obj, "EndPoint"):
            obj.addProperty("App::PropertyVector", "EndPoint", "SketchPrint", "End point")
        if not hasattr(obj, "OffsetVector"):
            obj.addProperty("App::PropertyVector", "OffsetVector", "SketchPrint", "Extension offset")
        if not hasattr(obj, "MeasuredValue"):
            obj.addProperty("App::PropertyFloat", "MeasuredValue", "SketchPrint", "Measured value in mm")
        if not hasattr(obj, "DisplayText"):
            obj.addProperty("App::PropertyString", "DisplayText", "SketchPrint", "Formatted dimension text")
        if not hasattr(obj, "LinkedObjectName"):
            obj.addProperty("App::PropertyString", "LinkedObjectName", "SketchPrint", "Referenced object")
            obj.LinkedObjectName = ""
        if not hasattr(obj, "StartVertexIndex"):
            obj.addProperty("App::PropertyInteger", "StartVertexIndex", "SketchPrint", "Start vertex index")
            obj.StartVertexIndex = -1
        if not hasattr(obj, "EndVertexIndex"):
            obj.addProperty("App::PropertyInteger", "EndVertexIndex", "SketchPrint", "End vertex index")
            obj.EndVertexIndex = -1
        if not hasattr(obj, "Tag"):
            obj.addProperty("App::PropertyString", "Tag", "SketchPrint", "Visibility tag")
            obj.Tag = "Untagged"

    def onDocumentRestored(self, obj: Any) -> None:
        self.ensure_properties(obj)


class ViewProviderGuide:
    """Lazy Coin3D ViewProvider for GuideLine, GuidePoint, and Dimension3D."""

    def __init__(self, vobj: Any) -> None:
        self.vobj = vobj
        vobj.Proxy = self

    def attach(self, vobj: Any) -> None:
        self.vobj = vobj
        try:
            from pivy import coin  # type: ignore

            sep = coin.SoSeparator()
            col = coin.SoBaseColor()
            col.rgb.setValue(0.26, 0.26, 0.26)
            sep.addChild(col)
            style = coin.SoDrawStyle()
            style.linePattern = 0x0F0F
            sep.addChild(style)
            coords = coin.SoCoordinate3()
            sep.addChild(coords)
            lines = coin.SoLineSet()
            sep.addChild(lines)
            self._coords = coords
            self._lines = lines
            self.updateData(vobj.Object, "")
            vobj.addDisplayMode(sep, "Default")
        except Exception:
            pass

    def updateData(self, obj: Any, prop: str) -> None:
        if not hasattr(self, "_coords") or obj is None:
            return
        stype = getattr(obj, "SketchPrintType", "")
        if stype == "GuideLine":
            o = obj.Origin
            d = obj.Direction
            if d.Length > 1e-9:
                u = d * (5000.0 / d.Length)
                p0 = (o.x - u.x, o.y - u.y, o.z - u.z)
                p1 = (o.x + u.x, o.y + u.y, o.z + u.z)
                self._coords.point.setValues(0, 2, [p0, p1])
                self._lines.numVertices.setValue(2)
        elif stype == "GuidePoint":
            o = obj.Origin
            p = obj.Position
            self._coords.point.setValues(0, 2, [(o.x, o.y, o.z), (p.x, p.y, p.z)])
            self._lines.numVertices.setValue(2)
        elif stype == "Dimension3D":
            s = obj.StartPoint
            e = obj.EndPoint
            off = obj.OffsetVector
            pts = [
                (s.x, s.y, s.z),
                (s.x + off.x, s.y + off.y, s.z + off.z),
                (e.x + off.x, e.y + off.y, e.z + off.z),
                (e.x, e.y, e.z),
            ]
            self._coords.point.setValues(0, 4, pts)
            self._lines.numVertices.setValue(4)

    def getDisplayModes(self, vobj: Any) -> list[str]:
        return ["Default"]

    def getDefaultDisplayMode(self) -> str:
        return "Default"

    def getIcon(self) -> str:
        obj = getattr(getattr(self, "vobj", None), "Object", None)
        if getattr(obj, "SketchPrintType", "") == "Dimension3D":
            return get_icon_path("SP_Tree_Dimension3D.svg")
        return get_icon_path("SP_Tree_Guide.svg")

    def dumps(self) -> None:
        return None

    def loads(self, state: Any) -> None:
        return None


def _attach_gui_vp(obj: Any) -> None:
    try:
        FreeCAD = _freecad()
        if getattr(FreeCAD, "GuiUp", False) and getattr(obj, "ViewObject", None) is not None:
            ViewProviderGuide(obj.ViewObject)
    except Exception:
        pass


def create_guide_line(
    doc: Any,
    origin: Any,
    direction: Any,
    name: str = "GuideLine",
    tag: str = "Untagged",
) -> Any:
    """Create an infinite construction GuideLine."""
    if doc is None:
        raise ValueError("Document cannot be None")
    d = _vec(direction)
    if d.Length <= 1e-12:
        raise ValueError("GuideLine direction cannot be zero")
    d = d * (1.0 / d.Length)
    obj = doc.addObject("App::FeaturePython", name)
    GuideLineProxy(obj)
    obj.Origin = _vec(origin)
    obj.Direction = d
    obj.Tag = str(tag)
    _attach_gui_vp(obj)
    return obj


def create_guide_point(
    doc: Any,
    position: Any,
    origin: Any = None,
    name: str = "GuidePoint",
    tag: str = "Untagged",
) -> Any:
    """Create a construction GuidePoint (with optional dashed tail from origin)."""
    if doc is None:
        raise ValueError("Document cannot be None")
    pos = _vec(position)
    orig = _vec(origin) if origin is not None else pos
    obj = doc.addObject("App::FeaturePython", name)
    GuidePointProxy(obj)
    obj.Position = pos
    obj.Origin = orig
    obj.Tag = str(tag)
    _attach_gui_vp(obj)
    return obj


def create_dimension_3d(
    doc: Any,
    start_pt: Any,
    end_pt: Any = None,
    dim_kind: str = "linear",
    radius: Optional[float] = None,
    offset: Any = (0.0, 0.0, 10.0),
    linked_obj: Any = None,
    start_v_idx: int = -1,
    end_v_idx: int = -1,
    name: str = "Dim3D",
    tag: str = "Untagged",
) -> Any:
    """Create a linear, radial, or diameter 3D dimension entity."""
    if doc is None:
        raise ValueError("Document cannot be None")
    s = _vec(start_pt)
    e = _vec(end_pt) if end_pt is not None else s
    obj = doc.addObject("App::FeaturePython", name)
    Dimension3DProxy(obj)
    obj.DimKind = str(dim_kind)
    obj.StartPoint = s
    obj.EndPoint = e
    obj.OffsetVector = _vec(offset)
    obj.LinkedObjectName = getattr(linked_obj, "Name", "") if linked_obj is not None else ""
    obj.StartVertexIndex = int(start_v_idx)
    obj.EndVertexIndex = int(end_v_idx)
    obj.Tag = str(tag)

    if dim_kind == "radius" and radius is not None:
        val = abs(float(radius))
        obj.MeasuredValue = val
        obj.DisplayText = f"R {format_length(val)}"
    elif dim_kind == "diameter" and radius is not None:
        val = 2.0 * abs(float(radius))
        obj.MeasuredValue = val
        obj.DisplayText = f"\u00d8 {format_length(val)}"
    else:
        val = float((e - s).Length)
        obj.MeasuredValue = val
        obj.DisplayText = format_length(val)

    _attach_gui_vp(obj)
    return obj


def recompute_dimension(dim_obj: Any, doc: Any = None) -> float:
    """Refresh Dimension3D measurement from linked object vertex indices if linked."""
    if dim_obj is None or getattr(dim_obj, "SketchPrintType", "") != "Dimension3D":
        raise ValueError("Expected a Dimension3D object")

    target_doc = doc or getattr(dim_obj, "Document", None)
    obj_name = getattr(dim_obj, "LinkedObjectName", "")
    i0 = int(getattr(dim_obj, "StartVertexIndex", -1))
    i1 = int(getattr(dim_obj, "EndVertexIndex", -1))

    if target_doc is not None and obj_name and i0 >= 0 and i1 >= 0:
        linked = target_doc.getObject(obj_name)
        shape = getattr(linked, "Shape", None) if linked is not None else None
        if shape is not None and not shape.isNull():
            verts = list(shape.Vertexes)
            if i0 < len(verts) and i1 < len(verts):
                dim_obj.StartPoint = verts[i0].Point
                dim_obj.EndPoint = verts[i1].Point

    if dim_obj.DimKind == "linear":
        val = float((dim_obj.EndPoint - dim_obj.StartPoint).Length)
        dim_obj.MeasuredValue = val
        dim_obj.DisplayText = format_length(val)
    return float(dim_obj.MeasuredValue)


def index_guides_into_spatial_index(
    doc: Any,
    spatial_index: Any,
    tag_manager: Any = None,
) -> int:
    """Register all visible GuideLines and GuidePoints from doc into SpatialIndex."""
    count = 0
    if doc is None or spatial_index is None:
        return 0
    for obj in getattr(doc, "Objects", []):
        stype = getattr(obj, "SketchPrintType", "")
        if stype not in ("GuideLine", "GuidePoint"):
            continue
        if tag_manager is not None and not tag_manager.is_object_visible(doc, obj):
            continue
        if stype == "GuideLine":
            spatial_index.add_guide_line(obj.Origin, obj.Direction, entity_id=obj.Name)
            count += 1
        elif stype == "GuidePoint":
            spatial_index.add_guide_point(obj.Position, entity_id=obj.Name)
            count += 1
    return count
