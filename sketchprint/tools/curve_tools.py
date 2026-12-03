"""RF-005 Circle (C), RF-006 Arc 2pt/3pt (A), and RF-007 Polygon tools."""

from __future__ import annotations

from typing import Any, Dict, Optional

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.core.units_helper import format_length
from sketchprint.core.vcb_parser import VCBKind, VCBParseError, VCBValue
from sketchprint.geometry.primitives import (
    make_arc_2pt_edge,
    make_arc_3pt_edge,
    make_circle_edge,
    make_polygon_edges,
)
from sketchprint.inference.raycaster import vec_dist
from sketchprint.inference.snap_types import AxisLock, SnapResult, SnapType, Vec3
from sketchprint.objects.solid_proxy import apply_edges_to_solid, get_or_create_active_solid
from sketchprint.tools.base_tool import InteractiveTool, ToolState


class CircleTool(InteractiveTool):
    """RF-005 Analytical Circle tool generating exact Part.Circle B-Rep curves."""

    tool_id = "circle"
    transaction_name = "SketchPrint Circle"
    vcb_label = translate("SketchPrint", "Raio:")
    vcb_mode = "length"
    accepts_vcb = True
    status_hint = translate(
        "SketchPrint",
        "Circulo (C): clique centro, arraste ou digite o raio + Enter (curva analitica B-Rep)",
    )

    def __init__(self, target_solid: Any = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.target_solid = target_solid
        self.work_normal: Vec3 = (0.0, 0.0, 1.0)
        self._preview_radius: float = 10.0

    def _resolve_target_solid(self) -> Any:
        if self.target_solid is not None:
            return self.target_solid
        if self.doc is None:
            raise RuntimeError("CircleTool requires an active FreeCAD Document or target_solid")
        self.target_solid = get_or_create_active_solid(self.doc)
        return self.target_solid

    def _current_normal(self) -> Vec3:
        lock = self.snap_engine.active_lock
        if lock == AxisLock.X:
            return (1.0, 0.0, 0.0)
        if lock == AxisLock.Y:
            return (0.0, 1.0, 0.0)
        if lock == AxisLock.Z:
            return (0.0, 0.0, 1.0)
        return self.work_normal

    def on_drag_start(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> None:
        if snap.normal is not None:
            self.work_normal = snap.normal
        self._preview_radius = 0.0

    def update_preview(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> None:
        if self.origin_point is None:
            return
        self._preview_radius = vec_dist(self.origin_point, snap.point)
        self._notify_vcb(self.vcb_label, format_length(self._preview_radius))

    def build_commit_params(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> Dict[str, Any]:
        radius = vec_dist(self.origin_point, snap.point)
        return {
            "center": self.origin_point,
            "normal": self._current_normal(),
            "radius": radius,
        }

    def build_commit_params_from_vcb(self, vcb_value: VCBValue) -> Dict[str, Any]:
        if vcb_value.kind != VCBKind.LENGTH or vcb_value.value is None:
            raise VCBParseError("CircleTool requires a scalar radius")
        return {
            "center": self.origin_point,
            "normal": self._current_normal(),
            "radius": float(vcb_value.value),
        }

    def build_post_adjust_params(self, vcb_value: VCBValue, previous_params: Any) -> Dict[str, Any]:
        if vcb_value.kind != VCBKind.LENGTH or vcb_value.value is None:
            raise VCBParseError("CircleTool requires a scalar radius")
        updated = dict(previous_params)
        updated["radius"] = float(vcb_value.value)
        return updated

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = self._resolve_target_solid()
        edge = make_circle_edge(params["center"], params["normal"], params["radius"])
        res = apply_edges_to_solid(solid, [edge])
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class ArcTool(InteractiveTool):
    """RF-006 Analytical 2-point and 3-point Arc tool (Part.ArcOfCircle)."""

    tool_id = "arc"
    transaction_name = "SketchPrint Arc"
    vcb_label = translate("SketchPrint", "Flecha / Raio:")
    vcb_mode = "arc"
    accepts_vcb = True
    status_hint = translate(
        "SketchPrint",
        "Arco (A): clique inicio, fim e abaulamento (ou digite flecha / <raio>r)",
    )

    def __init__(self, target_solid: Any = None, mode: str = "2pt", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.target_solid = target_solid
        self.mode = mode  # "2pt" or "3pt"
        self.work_normal: Vec3 = (0.0, 0.0, 1.0)
        self.second_point: Optional[Vec3] = None
        self.last_half_circle_inference: Optional[SnapType] = None

    def _resolve_target_solid(self) -> Any:
        if self.target_solid is not None:
            return self.target_solid
        if self.doc is None:
            raise RuntimeError("ArcTool requires an active FreeCAD Document or target_solid")
        self.target_solid = get_or_create_active_solid(self.doc)
        return self.target_solid

    def commit_arc_2pt(
        self,
        p1: Vec3,
        p2: Vec3,
        bulge: Optional[float] = None,
        bulge_point: Optional[Vec3] = None,
        radius: Optional[float] = None,
        normal: Vec3 = (0.0, 0.0, 1.0),
    ) -> Any:
        self.origin_point = p1
        self.second_point = p2
        self.work_normal = normal
        if bulge is not None:
            self.last_half_circle_inference = self.snap_engine.check_half_circle_inference(
                vec_dist(p1, p2), bulge
            )
        return self._execute_commit(
            {
                "mode": "2pt",
                "p1": p1,
                "p2": p2,
                "bulge": bulge,
                "bulge_point": bulge_point,
                "radius": radius,
                "normal": normal,
            }
        )

    def commit_arc_3pt(self, p1: Vec3, p2: Vec3, p3: Vec3) -> Any:
        self.origin_point = p1
        self.second_point = p2
        return self._execute_commit(
            {
                "mode": "3pt",
                "p1": p1,
                "p2": p2,
                "p3": p3,
            }
        )

    def build_post_adjust_params(self, vcb_value: VCBValue, previous_params: Any) -> Dict[str, Any]:
        updated = dict(previous_params)
        if updated.get("mode") != "2pt":
            raise VCBParseError("VCB PostAdjust is supported for 2-point arcs")
        if vcb_value.kind == VCBKind.RADIUS and vcb_value.value is not None:
            updated["radius"] = float(vcb_value.value)
            updated["bulge"] = None
            updated["bulge_point"] = None
        elif vcb_value.kind == VCBKind.LENGTH and vcb_value.value is not None:
            updated["bulge"] = float(vcb_value.value)
            updated["radius"] = None
            updated["bulge_point"] = None
        else:
            raise VCBParseError("ArcTool expects bulge length or <radius>r")
        return updated

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = self._resolve_target_solid()
        if params.get("mode") == "3pt":
            edge = make_arc_3pt_edge(params["p1"], params["p2"], params["p3"])
        else:
            edge = make_arc_2pt_edge(
                params["p1"],
                params["p2"],
                bulge=params.get("bulge"),
                bulge_point=params.get("bulge_point"),
                normal=params.get("normal", self.work_normal),
                radius=params.get("radius"),
            )
        res = apply_edges_to_solid(solid, [edge])
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class PolygonTool(InteractiveTool):
    """RF-007 Regular N-sided Polygon tool supporting <N>s and inscribed/circumscribed radius."""

    tool_id = "polygon"
    transaction_name = "SketchPrint Polygon"
    vcb_label = translate("SketchPrint", "Raio / Lados:")
    vcb_mode = None
    accepts_vcb = True
    status_hint = translate(
        "SketchPrint",
        "Poligono: digite <N>s para alterar lados (padrao 6s), clique centro e raio (Ctrl = circunscrito)",
    )

    def __init__(
        self,
        target_solid: Any = None,
        sides: int = 6,
        circumscribed: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.target_solid = target_solid
        self.sides: int = int(sides)
        self.circumscribed: bool = bool(circumscribed)
        self.work_normal: Vec3 = (0.0, 0.0, 1.0)

    def _resolve_target_solid(self) -> Any:
        if self.target_solid is not None:
            return self.target_solid
        if self.doc is None:
            raise RuntimeError("PolygonTool requires an active FreeCAD Document or target_solid")
        self.target_solid = get_or_create_active_solid(self.doc)
        return self.target_solid

    def toggle_circumscribed(self) -> bool:
        self.circumscribed = not self.circumscribed
        return self.circumscribed

    def on_drag_start(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> None:
        if snap.normal is not None:
            self.work_normal = snap.normal

    def on_vcb_commit(self, raw_text: str) -> Any:
        parsed = self.parse_vcb_input(raw_text)
        # Allow setting sides ("8s") before picking radius or before first click
        if parsed.kind == VCBKind.SIDES and parsed.count is not None and self.state != ToolState.COMMITTED_POST_ADJUST:
            self.sides = parsed.count
            self._notify_vcb(self.vcb_label, f"{self.sides}s")
            return self.sides
        return super().on_vcb_commit(raw_text)

    def build_commit_params(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> Dict[str, Any]:
        return {
            "center": self.origin_point,
            "normal": self.work_normal,
            "radius": vec_dist(self.origin_point, snap.point),
            "sides": self.sides,
            "circumscribed": self.circumscribed,
        }

    def build_commit_params_from_vcb(self, vcb_value: VCBValue) -> Dict[str, Any]:
        if vcb_value.kind != VCBKind.LENGTH or vcb_value.value is None:
            raise VCBParseError("PolygonTool requires radius length or <N>s")
        return {
            "center": self.origin_point,
            "normal": self.work_normal,
            "radius": float(vcb_value.value),
            "sides": self.sides,
            "circumscribed": self.circumscribed,
        }

    def build_post_adjust_params(self, vcb_value: VCBValue, previous_params: Any) -> Dict[str, Any]:
        updated = dict(previous_params)
        if vcb_value.kind == VCBKind.SIDES and vcb_value.count is not None:
            self.sides = vcb_value.count
            updated["sides"] = vcb_value.count
        elif vcb_value.kind == VCBKind.LENGTH and vcb_value.value is not None:
            updated["radius"] = float(vcb_value.value)
        else:
            raise VCBParseError("PolygonTool PostAdjust accepts <N>s or radius length")
        return updated

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = self._resolve_target_solid()
        edges = make_polygon_edges(
            params["center"],
            params["normal"],
            radius=params["radius"],
            sides=params["sides"],
            circumscribed=params["circumscribed"],
        )
        res = apply_edges_to_solid(solid, edges)
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class CircleCommand:
    """FreeCAD GUI command registering SketchPrint_Circle (RF-005)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_Circle.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Circulo"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Desenhar circulo analitico B-Rep exato sem facetas (C)",
            ),
            "Accel": "C",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("circle")


class ArcCommand:
    """FreeCAD GUI command registering SketchPrint_Arc (RF-006)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_Arc2Pt.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Arco 2 Pontos"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Desenhar arco circular analitico por 2 pontos e abaulamento (A)",
            ),
            "Accel": "A",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("arc")


class Arc3PtCommand:
    """FreeCAD GUI command registering SketchPrint_Arc3Pt (RF-006)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_Arc3Pt.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Arco 3 Pontos"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Desenhar arco circular analitico passando por 3 pontos",
            ),
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("arc_3pt")


class PolygonCommand:
    """FreeCAD GUI command registering SketchPrint_Polygon (RF-007)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_Polygon.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Poligono"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Desenhar poligono regular facetado (digite Ns para lados)",
            ),
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("polygon")
