"""Complete RF-001 Select Tool (single/double/triple click, box containment/crossing, modifiers)."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, Iterable, Optional, Sequence, Set, Tuple, TypeVar

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.geometry.face_utils import (
    get_connected_component,
    get_face_with_boundary_edges,
    select_subshapes_in_box,
)
from sketchprint.inference.snap_types import SnapResult, Vec3
from sketchprint.tools.base_tool import InteractiveTool, ToolState

_T = TypeVar("_T")


class BoxSelectMode(Enum):
    CONTAINMENT = "containment"  # Left -> Right: solid blue
    CROSSING = "crossing"        # Right -> Left: dashed green


def classify_box_mode(start_x: float, end_x: float) -> BoxSelectMode:
    """Classify box selection per RF-001: L->R is containment, R->L is crossing."""
    if end_x < start_x:
        return BoxSelectMode.CROSSING
    return BoxSelectMode.CONTAINMENT


def apply_selection_modifiers(
    current: Set[_T],
    picked: Iterable[_T],
    shift: bool = False,
    ctrl: bool = False,
) -> Set[_T]:
    """Apply RF-001 modifiers: Shift=toggle, Ctrl=add, Ctrl+Shift=remove, none=replace."""
    picked_set = set(picked)
    if ctrl and shift:
        return set(current) - picked_set
    if ctrl:
        return set(current) | picked_set
    if shift:
        return set(current) ^ picked_set
    return picked_set


class SelectTool(InteractiveTool):
    """RF-001 Select Tool supporting click/multi-click topology, box modes, and modifiers."""

    tool_id = "select"
    transaction_name = "SketchPrint Select"
    vcb_label = translate("SketchPrint", "Selecao:")
    vcb_mode = None
    accepts_vcb = False
    status_hint = translate(
        "SketchPrint",
        "Selecionar (Space): 1x sub-entidade | 2x face+arestas | 3x conectado | Caixa Esq->Dir=contido, Dir->Esq=cruzado",
    )

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.drag_start_px: Optional[Tuple[float, float]] = None
        self.drag_current_px: Optional[Tuple[float, float]] = None
        self.last_box_mode: Optional[BoxSelectMode] = None
        self.last_box_corners: Optional[Tuple[Vec3, Vec3, Vec3, Vec3]] = None
        self.selected_faces: Set[int] = set()
        self.selected_edges: Set[int] = set()

    def clear_selection(self) -> None:
        self.selected_faces.clear()
        self.selected_edges.clear()

    def select_click(
        self,
        shape: Any,
        face_index: Optional[int] = None,
        edge_index: Optional[int] = None,
        click_count: int = 1,
        shift: bool = False,
        ctrl: bool = False,
    ) -> Tuple[Set[int], Set[int]]:
        """Select face/edge according to click_count (1, 2, or 3) and modifiers."""
        picked_faces: Set[int] = set()
        picked_edges: Set[int] = set()

        if click_count <= 1:
            if face_index is not None:
                picked_faces.add(face_index)
            if edge_index is not None:
                picked_edges.add(edge_index)
        elif click_count == 2:
            if face_index is not None:
                f_idxs, e_idxs = get_face_with_boundary_edges(shape, face_index)
                picked_faces.update(f_idxs)
                picked_edges.update(e_idxs)
            elif edge_index is not None:
                picked_edges.add(edge_index)
        else:
            f_idxs, e_idxs = get_connected_component(
                shape,
                seed_face_index=face_index,
                seed_edge_index=edge_index,
            )
            picked_faces.update(f_idxs)
            picked_edges.update(e_idxs)

        self.selected_faces = apply_selection_modifiers(
            self.selected_faces, picked_faces, shift=shift, ctrl=ctrl
        )
        self.selected_edges = apply_selection_modifiers(
            self.selected_edges, picked_edges, shift=shift, ctrl=ctrl
        )
        return set(self.selected_faces), set(self.selected_edges)

    def select_box(
        self,
        shape: Any,
        box_min: Any,
        box_max: Any,
        start_x: float,
        end_x: float,
        shift: bool = False,
        ctrl: bool = False,
    ) -> Tuple[BoxSelectMode, Set[int], Set[int]]:
        """Run containment (L->R) or crossing (R->L) box selection on shape."""
        mode = classify_box_mode(start_x, end_x)
        self.last_box_mode = mode
        f_idxs, e_idxs = select_subshapes_in_box(
            shape,
            box_min=box_min,
            box_max=box_max,
            crossing=(mode == BoxSelectMode.CROSSING),
        )
        self.selected_faces = apply_selection_modifiers(
            self.selected_faces, f_idxs, shift=shift, ctrl=ctrl
        )
        self.selected_edges = apply_selection_modifiers(
            self.selected_edges, e_idxs, shift=shift, ctrl=ctrl
        )
        return mode, set(self.selected_faces), set(self.selected_edges)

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
            "selected_faces": set(self.selected_faces),
            "selected_edges": set(self.selected_edges),
            "params": params,
        }


class SelectCommand:
    """FreeCAD GUI command registering SketchPrint_Select (RF-001)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SketchPrint.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Selecionar"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Selecionar faces, arestas, conectados ou caixa de selecao (Space)",
            ),
            "Accel": "Space",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("select")
