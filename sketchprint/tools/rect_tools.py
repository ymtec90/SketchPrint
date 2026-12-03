"""RF-003 Rectangle (R) and RF-004 Rotated Rectangle tools."""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Tuple

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.core.units_helper import format_length
from sketchprint.core.vcb_parser import VCBKind, VCBParseError, VCBValue
from sketchprint.geometry.face_utils import make_plane_basis, to_fc_vec
from sketchprint.geometry.primitives import make_rectangle_edges, make_rotated_rectangle_edges
from sketchprint.inference.raycaster import vec_dist, vec_dot, vec_norm, vec_sub
from sketchprint.inference.snap_types import AxisLock, SnapResult, SnapType, Vec3
from sketchprint.objects.solid_proxy import apply_edges_to_solid, get_or_create_active_solid
from sketchprint.tools.base_tool import InteractiveTool


class RectangleTool(InteractiveTool):
    """RF-003 Axis/Plane-aligned Rectangle tool with Square & Golden Section inference."""

    tool_id = "rectangle"
    transaction_name = "SketchPrint Rectangle"
    vcb_label = translate("SketchPrint", "Dimensoes:")
    vcb_mode = "pair_2d"
    accepts_vcb = True
    status_hint = translate(
        "SketchPrint",
        "Retangulo (R): clique dois cantos ou digite L;W na VCB (setas travam plano)",
    )

    def __init__(self, target_solid: Any = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.target_solid = target_solid
        self.work_normal: Vec3 = (0.0, 0.0, 1.0)
        self._preview_corner: Optional[Vec3] = None
        self.last_proportion_inference: Optional[SnapType] = None

    def _resolve_target_solid(self) -> Any:
        if self.target_solid is not None:
            return self.target_solid
        if self.doc is None:
            raise RuntimeError("RectangleTool requires an active FreeCAD Document or target_solid")
        self.target_solid = get_or_create_active_solid(self.doc)
        return self.target_solid

    def _current_normal(self) -> Vec3:
        lock = self.snap_engine.active_lock
        if lock == AxisLock.Z:
            return (0.0, 0.0, 1.0)
        if lock == AxisLock.X:
            return (1.0, 0.0, 0.0)
        if lock == AxisLock.Y:
            return (0.0, 1.0, 0.0)
        return self.work_normal

    def on_drag_start(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> None:
        if snap.normal is not None:
            self.work_normal = snap.normal
        self._preview_corner = snap.point

    def _compute_uv_dims(self, p1: Vec3, p2: Vec3, normal: Vec3) -> Tuple[float, float]:
        u, v, _ = make_plane_basis(normal)
        delta = to_fc_vec(p2) - to_fc_vec(p1)
        return float(delta.dot(u)), float(delta.dot(v))

    def update_preview(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> None:
        self._preview_corner = snap.point
        if self.origin_point is None:
            return
        normal = self._current_normal()
        du, dv = self._compute_uv_dims(self.origin_point, snap.point, normal)
        self.last_proportion_inference = self.snap_engine.check_rectangle_inference(abs(du), abs(dv))
        self._notify_vcb(self.vcb_label, f"{format_length(abs(du))}; {format_length(abs(dv))}")

        if self.overlay_manager.is_attached:
            from sketchprint.viewport.preview_mesh import build_wireframe_preview

            u, v, _ = make_plane_basis(normal)
            v1 = to_fc_vec(self.origin_point)
            c1 = v1 + u * du
            c2 = v1 + u * du + v * dv
            c3 = v1 + v * dv
            p0 = (v1.x, v1.y, v1.z)
            p1 = (c1.x, c1.y, c1.z)
            p2 = (c2.x, c2.y, c2.z)
            p3 = (c3.x, c3.y, c3.z)
            color = "#424242" if self.last_proportion_inference else "#1E88E5"
            node = build_wireframe_preview([(p0, p1), (p1, p2), (p2, p3), (p3, p0)], color_hex=color)
            self.overlay_manager.set_preview_nodes([node])

    def build_commit_params(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> Dict[str, Any]:
        return {
            "p1": self.origin_point,
            "p2": snap.point,
            "normal": self._current_normal(),
        }

    def _pair_to_p2(
        self,
        p1: Vec3,
        normal: Vec3,
        val_x: Optional[float],
        val_y: Optional[float],
        fallback_p2: Optional[Vec3],
    ) -> Vec3:
        u, v, _ = make_plane_basis(normal)
        cur_du, cur_dv = (
            self._compute_uv_dims(p1, fallback_p2, normal)
            if fallback_p2 is not None
            else (10.0, 10.0)
        )
        du = float(val_x) if val_x is not None else cur_du
        dv = float(val_y) if val_y is not None else cur_dv
        if val_x is not None and val_x > 0 and cur_du < 0:
            du = -du
        if val_y is not None and val_y > 0 and cur_dv < 0:
            dv = -dv
        p2_fc = to_fc_vec(p1) + u * du + v * dv
        return (float(p2_fc.x), float(p2_fc.y), float(p2_fc.z))

    def build_commit_params_from_vcb(self, vcb_value: VCBValue) -> Dict[str, Any]:
        if vcb_value.kind != VCBKind.PAIR_2D or vcb_value.values is None:
            raise VCBParseError("RectangleTool requires 2D pair L;W or L,W")
        if self.origin_point is None:
            raise VCBParseError("Pick first corner before typing dimensions")
        normal = self._current_normal()
        p2 = self._pair_to_p2(
            self.origin_point,
            normal,
            vcb_value.values[0],
            vcb_value.values[1],
            self._preview_corner,
        )
        return {"p1": self.origin_point, "p2": p2, "normal": normal}

    def build_post_adjust_params(self, vcb_value: VCBValue, previous_params: Any) -> Dict[str, Any]:
        if vcb_value.kind != VCBKind.PAIR_2D or vcb_value.values is None:
            raise VCBParseError("RectangleTool requires 2D pair L;W or L,W")
        p1 = previous_params["p1"]
        normal = previous_params["normal"]
        p2 = self._pair_to_p2(
            p1,
            normal,
            vcb_value.values[0],
            vcb_value.values[1],
            previous_params["p2"],
        )
        return {"p1": p1, "p2": p2, "normal": normal}

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = self._resolve_target_solid()
        edges = make_rectangle_edges(params["p1"], params["p2"], normal=params["normal"])
        res = apply_edges_to_solid(solid, edges)
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class RotatedRectangleTool(InteractiveTool):
    """RF-004 Rotated Rectangle tool with 3-point orientation and tilt angle support."""

    tool_id = "rotated_rectangle"
    transaction_name = "SketchPrint Rotated Rectangle"
    vcb_label = translate("SketchPrint", "Largura;Angulo:")
    vcb_mode = "pair_2d"
    accepts_vcb = True
    status_hint = translate(
        "SketchPrint",
        "Retangulo Rotacionado: defina base (p1, p2) e largura/inclinacao",
    )

    def __init__(self, target_solid: Any = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.target_solid = target_solid
        self.base_p2: Optional[Vec3] = None
        self.ref_normal: Vec3 = (0.0, 0.0, 1.0)

    def _resolve_target_solid(self) -> Any:
        if self.target_solid is not None:
            return self.target_solid
        if self.doc is None:
            raise RuntimeError("RotatedRectangleTool requires an active FreeCAD Document or target_solid")
        self.target_solid = get_or_create_active_solid(self.doc)
        return self.target_solid

    def commit_rotated_rectangle(
        self,
        p1: Vec3,
        p2: Vec3,
        width: float,
        tilt_angle_deg: float = 0.0,
        ref_normal: Vec3 = (0.0, 0.0, 1.0),
    ) -> Any:
        """Execute rotated rectangle creation inside PostAdjustSession."""
        self.origin_point = p1
        self.base_p2 = p2
        self.ref_normal = ref_normal
        return self._execute_commit(
            {
                "p1": p1,
                "p2": p2,
                "width": float(width),
                "tilt_angle_deg": float(tilt_angle_deg),
                "ref_normal": ref_normal,
            }
        )

    def build_commit_params(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> Dict[str, Any]:
        p1 = self.origin_point
        p2 = self.base_p2 or snap.point
        delta = vec_sub(snap.point, p1)
        base_dir = vec_norm(vec_sub(p2, p1)) if vec_dist(p1, p2) > 1e-6 else (1.0, 0.0, 0.0)
        proj = vec_dot(delta, base_dir)
        perp = (
            delta[0] - base_dir[0] * proj,
            delta[1] - base_dir[1] * proj,
            delta[2] - base_dir[2] * proj,
        )
        width = math.sqrt(perp[0] ** 2 + perp[1] ** 2 + perp[2] ** 2)
        return {
            "p1": p1,
            "p2": p2,
            "width": width,
            "tilt_angle_deg": 0.0,
            "ref_normal": self.ref_normal,
        }

    def build_post_adjust_params(self, vcb_value: VCBValue, previous_params: Any) -> Dict[str, Any]:
        updated = dict(previous_params)
        if vcb_value.kind == VCBKind.LENGTH and vcb_value.value is not None:
            updated["width"] = float(vcb_value.value)
        elif vcb_value.kind == VCBKind.ANGLE and vcb_value.value is not None:
            updated["tilt_angle_deg"] = float(vcb_value.value)
        elif vcb_value.kind == VCBKind.PAIR_2D and vcb_value.values is not None:
            if vcb_value.values[0] is not None:
                updated["width"] = float(vcb_value.values[0])
            if vcb_value.values[1] is not None:
                updated["tilt_angle_deg"] = float(vcb_value.values[1])
        else:
            raise VCBParseError("Unsupported VCB value for RotatedRectangleTool")
        return updated

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = self._resolve_target_solid()
        edges = make_rotated_rectangle_edges(
            params["p1"],
            params["p2"],
            width=params["width"],
            tilt_angle_deg=params["tilt_angle_deg"],
            ref_normal=params["ref_normal"],
        )
        res = apply_edges_to_solid(solid, edges)
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class RectangleCommand:
    """FreeCAD GUI command registering SketchPrint_Rectangle (RF-003)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_Rectangle.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Retangulo"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Desenhar retangulo B-Rep com divisao automatica de faces (R)",
            ),
            "Accel": "R",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("rectangle")


class RotatedRectangleCommand:
    """FreeCAD GUI command registering SketchPrint_RotatedRectangle (RF-004)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_RotatedRectangle.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Retangulo Rotacionado"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Desenhar retangulo em plano ou inclinacao arbitraria",
            ),
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("rotated_rectangle")
