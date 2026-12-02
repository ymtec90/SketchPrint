"""Scenegraph hygiene manager for temporary Coin3D overlays (PRD Section 8.5)."""

from __future__ import annotations

from typing import Any, Optional, Sequence

from sketchprint.inference.snap_types import SnapResult, SnapType, Vec3
from sketchprint.viewport.markers import (
    _coin,
    _polyline_node,
    build_inference_line,
    build_snap_marker,
    build_tooltip_node,
    hex_to_rgb,
)


class OverlayManager:
    """Mounts all temporary Coin3D graphics under a single UNPICKABLE SoSeparator."""

    def __init__(self, scene_graph: Any = None) -> None:
        self._explicit_scene_graph = scene_graph
        self._attached_scene_graph: Any = None
        self._root_overlay: Any = None
        self._preview_group: Any = None
        self._annotation_group: Any = None

    @property
    def is_attached(self) -> bool:
        return self._attached_scene_graph is not None and self._root_overlay is not None

    @property
    def root_node(self) -> Any:
        return self._root_overlay

    def _ensure_nodes(self) -> None:
        if self._root_overlay is not None:
            return
        coin = _coin()
        root = coin.SoSeparator()
        root.setName("SketchPrint_OverlayRoot")

        # Never intercept geometry picking against temporary overlays
        pick_style = coin.SoPickStyle()
        pick_style.style = coin.SoPickStyle.UNPICKABLE
        root.addChild(pick_style)

        self._preview_group = coin.SoSeparator()
        self._preview_group.setName("SketchPrint_PreviewGroup")
        root.addChild(self._preview_group)

        self._annotation_group = coin.SoAnnotation()
        self._annotation_group.setName("SketchPrint_AnnotationGroup")
        root.addChild(self._annotation_group)

        self._root_overlay = root

    @staticmethod
    def _resolve_active_scene_graph() -> Any:
        try:
            import FreeCAD  # type: ignore

            if not getattr(FreeCAD, "GuiUp", False):
                return None
            import FreeCADGui  # type: ignore

            doc = getattr(FreeCADGui, "ActiveDocument", None)
            view = getattr(doc, "ActiveView", None) if doc is not None else None
            if view is not None and hasattr(view, "getSceneGraph"):
                return view.getSceneGraph()
        except Exception:
            pass
        return None

    def attach(self, scene_graph: Any = None) -> bool:
        """Attach the overlay root separator to the target scenegraph."""
        target = scene_graph or self._explicit_scene_graph or self._resolve_active_scene_graph()
        if target is None:
            return False
        if self._attached_scene_graph is target:
            return True
        self.detach()
        self._ensure_nodes()
        if target.findChild(self._root_overlay) < 0:
            target.addChild(self._root_overlay)
        self._attached_scene_graph = target
        return True

    def detach(self) -> None:
        """Idempotently clear and remove the overlay separator from the scenegraph."""
        try:
            self.clear()
            if self._attached_scene_graph is not None and self._root_overlay is not None:
                if self._attached_scene_graph.findChild(self._root_overlay) >= 0:
                    self._attached_scene_graph.removeChild(self._root_overlay)
        finally:
            self._attached_scene_graph = None

    def clear(self) -> None:
        """Remove all temporary children from preview and annotation groups."""
        if self._preview_group is not None:
            self._preview_group.removeAllChildren()
        if self._annotation_group is not None:
            self._annotation_group.removeAllChildren()

    def clear_preview(self) -> None:
        if self._preview_group is not None:
            self._preview_group.removeAllChildren()

    def set_preview_nodes(self, nodes: Sequence[Any]) -> None:
        """Replace temporary preview nodes."""
        self._ensure_nodes()
        self._preview_group.removeAllChildren()
        for node in nodes:
            if node is not None:
                self._preview_group.addChild(node)

    def set_snap_result(
        self,
        snap: Optional[SnapResult],
        origin: Optional[Vec3] = None,
        show_tooltip: bool = True,
    ) -> None:
        """Render the active snap marker, directional/FromPoint inference line, and tooltip."""
        self._ensure_nodes()
        self._annotation_group.removeAllChildren()
        if snap is None or snap.snap_type == SnapType.NONE:
            return

        if origin is not None and snap.snap_type in (
            SnapType.ON_AXIS_X,
            SnapType.ON_AXIS_Y,
            SnapType.ON_AXIS_Z,
            SnapType.PARALLEL,
            SnapType.PERPENDICULAR,
            SnapType.TANGENT,
            SnapType.BISECTOR,
        ):
            self._annotation_group.addChild(
                build_inference_line(origin, snap.point, snap.color_hex, dashed=snap.locked)
            )

        if snap.reference_point is not None and (
            snap.snap_type == SnapType.FROM_POINT or snap.locked
        ):
            self._annotation_group.addChild(
                build_inference_line(
                    snap.reference_point,
                    snap.point,
                    snap.color_hex,
                    dashed=True,
                    line_width=1.5,
                )
            )

        self._annotation_group.addChild(build_snap_marker(snap))
        if show_tooltip and snap.tooltip:
            self._annotation_group.addChild(
                build_tooltip_node(snap.point, snap.tooltip, snap.color_hex)
            )

    def highlight_open_edges(
        self,
        edges: Sequence[Any],
        color_hex: str = "#FF3D00",
        line_width: float = 3.5,
    ) -> int:
        """Render non-manifold/open Part.Edge highlights inside the annotation overlay."""
        self._ensure_nodes()
        self._annotation_group.removeAllChildren()
        if not edges:
            return 0
        coin = _coin()
        rgb = hex_to_rgb(color_hex)
        count = 0
        for edge in edges:
            pts: list[Vec3] = []
            try:
                if hasattr(edge, "discretize"):
                    pts = [(float(p.x), float(p.y), float(p.z)) for p in edge.discretize(Deflection=0.1)]
                elif hasattr(edge, "Vertexes") and len(edge.Vertexes) >= 2:
                    pts = [
                        (float(v.Point.x), float(v.Point.y), float(v.Point.z))
                        for v in edge.Vertexes
                    ]
            except Exception:
                pts = []
            if len(pts) >= 2:
                self._annotation_group.addChild(
                    _polyline_node(coin, pts, rgb, width=float(line_width), dashed=False)
                )
                count += 1
        return count

    def __enter__(self) -> "OverlayManager":
        self.attach()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.detach()
