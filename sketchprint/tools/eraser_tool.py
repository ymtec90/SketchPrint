"""RF-014 Eraser tool (E) with sweep preview, coplanar healing, and Shift soft/smooth edge toggle."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.objects.solid_proxy import apply_erase_to_solid
from sketchprint.tools.base_tool import InteractiveTool, ToolState


class EraserTool(InteractiveTool):
    """RF-014 Interactive Eraser tool with click/sweep and Shift soft-edge mode."""

    tool_id = "eraser"
    transaction_name = "SketchPrint Eraser"
    vcb_label = translate("SketchPrint", "Borracha:")
    vcb_mode = None
    accepts_vcb = False
    status_hint = translate(
        "SketchPrint",
        "Borracha (E): clique ou arraste sobre arestas para apagar/fundir | Shift = suavizar/ocultar | Esc = cancelar",
    )

    def __init__(self, target_solid: Any = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.target_solid = target_solid
        self.soft_smooth: bool = False
        self._sweep_solid: Any = None
        self._pending_edges: List[int] = []

    def begin_sweep(self, solid: Any, soft_smooth: bool = False) -> None:
        """Start an atomic eraser sweep session without mutating the solid yet."""
        self._sweep_solid = solid
        self.target_solid = solid
        self.soft_smooth = bool(soft_smooth)
        self._pending_edges.clear()
        self.state = ToolState.DRAGGING_PREVIEW

    def sweep_edge(self, edge_index: int) -> None:
        """Mark an edge for erasure on sweep release and update highlight overlay."""
        ei = int(edge_index)
        if ei not in self._pending_edges:
            self._pending_edges.append(ei)
        if self.overlay_manager.is_attached and self._sweep_solid is not None:
            edges = list(getattr(self._sweep_solid.Shape, "Edges", []))
            segs = []
            for idx in self._pending_edges:
                if 0 <= idx < len(edges):
                    e = edges[idx]
                    p0 = e.Vertexes[0].Point
                    p1 = e.Vertexes[-1].Point
                    segs.append(((p0.x, p0.y, p0.z), (p1.x, p1.y, p1.z)))
            from sketchprint.viewport.preview_mesh import build_wireframe_preview

            color = "#00ACC1" if self.soft_smooth else "#E53935"
            self.overlay_manager.set_preview_nodes(
                [build_wireframe_preview(segs, color_hex=color, line_width=3.0)]
            )

    def commit_sweep(self) -> Any:
        """Commit all swept edges in a single atomic transaction."""
        if self._sweep_solid is None or not self._pending_edges:
            self.on_escape()
            return None
        solid = self._sweep_solid
        indices = list(self._pending_edges)
        soft = self.soft_smooth
        self._pending_edges.clear()
        return self.erase_edges(solid, indices, soft_smooth=soft)

    def on_escape(self) -> None:
        self._pending_edges.clear()
        self._sweep_solid = None
        super().on_escape()

    def erase_edges(
        self,
        solid: Any,
        edge_indices: Sequence[int],
        soft_smooth: Optional[bool] = None,
    ) -> Any:
        """Erase or soften specific edge indices in 1 atomic transaction."""
        self.target_solid = solid
        soft = self.soft_smooth if soft_smooth is None else bool(soft_smooth)
        return self._execute_commit(
            {
                "solid": solid,
                "edge_indices": [int(i) for i in edge_indices],
                "soft_smooth": soft,
            }
        )

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = params["solid"]
        res = apply_erase_to_solid(
            solid,
            edge_indices=params["edge_indices"],
            soft_smooth=params["soft_smooth"],
        )
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class EraserCommand:
    """FreeCAD GUI command registering SketchPrint_Eraser (RF-014)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SketchPrint.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Borracha"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Apagar arestas e fundir faces coplanares ou suavizar com Shift (E)",
            ),
            "Accel": "E",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("eraser")
