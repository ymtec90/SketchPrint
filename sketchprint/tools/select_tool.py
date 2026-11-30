"""Partial RF-001 Select Tool for M1 (box selection mode & Coin3D preview)."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, Optional, Sequence, Tuple

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.inference.snap_types import SnapResult, Vec3
from sketchprint.tools.base_tool import InteractiveTool, ToolState


class BoxSelectMode(Enum):
    CONTAINMENT = "containment"  # Left -> Right: solid blue
    CROSSING = "crossing"        # Right -> Left: dashed green


def classify_box_mode(start_x: float, end_x: float) -> BoxSelectMode:
    """Classify box selection per RF-001: L->R is containment, R->L is crossing."""
    if end_x < start_x:
        return BoxSelectMode.CROSSING
    return BoxSelectMode.CONTAINMENT


class SelectTool(InteractiveTool):
    """M1 Select Tool implementing click/drag box mode classification and Coin3D preview."""

    tool_id = "select"
    transaction_name = "SketchPrint Select"
    vcb_label = translate("SketchPrint", "Selecao:")
    vcb_mode = None
    accepts_vcb = False
    status_hint = translate(
        "SketchPrint",
        "Selecionar (Space): clique para selecionar ou arraste caixa (Esq->Dir = contido, Dir->Esq = cruzado)",
    )

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.drag_start_px: Optional[Tuple[float, float]] = None
        self.drag_current_px: Optional[Tuple[float, float]] = None
        self.last_box_mode: Optional[BoxSelectMode] = None
        self.last_box_corners: Optional[Tuple[Vec3, Vec3, Vec3, Vec3]] = None

    def start_box_drag(
        self,
        start_px: Tuple[float, float],
        start_world: Vec3,
    ) -> None:
        self.drag_start_px = start_px
        self.drag_current_px = start_px
        self.origin_point = start_world
        self.state = ToolState.DRAGGING_PREVIEW

    def update_box_drag(
        self,
        current_px: Tuple[float, float],
        corners_3d: Sequence[Vec3],
    ) -> BoxSelectMode:
        start_x = self.drag_start_px[0] if self.drag_start_px is not None else current_px[0]
        self.drag_current_px = current_px
        mode = classify_box_mode(start_x, current_px[0])
        self.last_box_mode = mode
        if len(corners_3d) >= 4:
            self.last_box_corners = (corners_3d[0], corners_3d[1], corners_3d[2], corners_3d[3])
            if self.overlay_manager.is_attached:
                from sketchprint.viewport.preview_mesh import build_selection_box_preview

                box_node = build_selection_box_preview(
                    self.last_box_corners,
                    crossing=(mode == BoxSelectMode.CROSSING),
                )
                self.overlay_manager.set_preview_nodes([box_node])
        return mode

    def on_drag_start(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> None:
        self.drag_start_px = (snap.point[0], snap.point[1])

    def update_preview(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> None:
        if self.origin_point is None:
            return
        ox, oy, oz = self.origin_point
        px, py, _ = snap.point
        corners = (
            (ox, oy, oz),
            (px, oy, oz),
            (px, py, oz),
            (ox, py, oz),
        )
        self.update_box_drag((px, py), corners)

    def apply_operation(self, params: Any) -> Any:
        return {
            "mode": self.last_box_mode or BoxSelectMode.CONTAINMENT,
            "corners": self.last_box_corners,
            "params": params,
        }


class SelectCommand:
    """FreeCAD GUI command registering SketchPrint_Select (RF-001 partial M1)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SketchPrint.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Selecionar"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Selecionar faces, arestas ou arrastar caixa de selecao (Space)",
            ),
            "Accel": "Space",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        ctrl = get_workbench_controller()
        ctrl.activate_tool("select")
