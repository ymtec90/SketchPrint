"""RF-002 Line Tool (L) with direct B-Rep imprinting, chaining, and VCB Post-Adjust."""

from __future__ import annotations

from typing import Any, Dict, Optional

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.core.units_helper import format_length
from sketchprint.core.vcb_parser import VCBKind, VCBParseError, VCBValue
from sketchprint.geometry.primitives import make_line_edge
from sketchprint.inference.raycaster import vec_dist, vec_norm, vec_scale, vec_sub, vec_add
from sketchprint.inference.snap_types import SnapResult, Vec3
from sketchprint.objects.solid_proxy import apply_edges_to_solid, get_or_create_active_solid
from sketchprint.tools.base_tool import InteractiveTool, ToolState


class LineTool(InteractiveTool):
    """RF-002 interactive 3D/planar Line tool."""

    tool_id = "line"
    transaction_name = "SketchPrint Line"
    vcb_label = translate("SketchPrint", "Comprimento:")
    vcb_mode = "length"
    accepts_vcb = True
    status_hint = translate(
        "SketchPrint",
        "Linha (L): clique origem e destino ou digite comprimento + Enter (Esc encerra cadeia)",
    )

    def __init__(self, target_solid: Any = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.target_solid = target_solid
        self.last_start_point: Optional[Vec3] = None
        self.last_end_point: Optional[Vec3] = None
        self._preview_target: Optional[Vec3] = None

    def _resolve_target_solid(self) -> Any:
        if self.target_solid is not None:
            return self.target_solid
        if self.doc is None:
            raise RuntimeError("LineTool requires an active FreeCAD Document or target_solid")
        self.target_solid = get_or_create_active_solid(self.doc)
        return self.target_solid

    def on_drag_start(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> None:
        self._preview_target = snap.point

    def update_preview(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> None:
        self._preview_target = snap.point
        if self.origin_point is None:
            return
        dist = vec_dist(self.origin_point, snap.point)
        self._notify_vcb(self.vcb_label, format_length(dist))
        if self.overlay_manager.is_attached:
            from sketchprint.viewport.preview_mesh import build_wireframe_preview

            node = build_wireframe_preview(
                [(self.origin_point, snap.point)],
                color_hex=snap.color_hex or "#1E88E5",
                line_width=2.0,
            )
            self.overlay_manager.set_preview_nodes([node])

    def build_commit_params(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> Dict[str, Any]:
        return {
            "start": self.origin_point,
            "end": snap.point,
        }

    def build_commit_params_from_vcb(self, vcb_value: VCBValue) -> Dict[str, Any]:
        if vcb_value.kind != VCBKind.LENGTH or vcb_value.value is None:
            raise VCBParseError("LineTool requires a scalar length")
        if self.origin_point is None:
            raise VCBParseError("Pick line origin first")
        target = self._preview_target or (
            self.current_snap.point if self.current_snap is not None else None
        )
        direction = (1.0, 0.0, 0.0)
        if target is not None and vec_dist(self.origin_point, target) > 1e-6:
            direction = vec_norm(vec_sub(target, self.origin_point))
        elif self.snap_engine.locked_direction is not None:
            direction = self.snap_engine.locked_direction
        end_pt = vec_add(self.origin_point, vec_scale(direction, float(vcb_value.value)))
        return {"start": self.origin_point, "end": end_pt}

    def build_post_adjust_params(self, vcb_value: VCBValue, previous_params: Any) -> Dict[str, Any]:
        if vcb_value.kind != VCBKind.LENGTH or vcb_value.value is None:
            raise VCBParseError("LineTool requires a scalar length")
        start = previous_params["start"]
        prev_end = previous_params["end"]
        direction = vec_norm(vec_sub(prev_end, start))
        new_end = vec_add(start, vec_scale(direction, float(vcb_value.value)))
        return {"start": start, "end": new_end}

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = self._resolve_target_solid()
        edge = make_line_edge(params["start"], params["end"])
        result = apply_edges_to_solid(solid, [edge])
        self.last_start_point = params["start"]
        self.last_end_point = params["end"]
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return result

    def continue_chain(self) -> bool:
        """Start next chained segment from last_end_point if available."""
        if self.last_end_point is None:
            return False
        if self.post_adjust_session is not None:
            self.post_adjust_session.close()
            self.post_adjust_session = None
        self.origin_point = self.last_end_point
        self._preview_target = self.last_end_point
        self.state = ToolState.DRAGGING_PREVIEW
        return True


class LineCommand:
    """FreeCAD GUI command registering SketchPrint_Line (RF-002)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("QuickDraw.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Linha"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Desenhar segmentos retos B-Rep com auto-fechamento e divisao de faces (L)",
            ),
            "Accel": "L",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("line")
