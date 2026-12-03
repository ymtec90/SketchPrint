"""Contextual tool cursors with modifier badges and HiDPI SVG rendering (RF-202, headless-safe)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional, Tuple

from sketchprint import get_icon_path


class CursorBadge(Enum):
    """Dynamic modifier badges drawn on the bottom-right corner of tool cursors."""

    NONE = "none"
    COPY = "copy"
    LOCK = "lock"
    EYEDROPPER = "eyedropper"
    SMOOTH = "smooth"


@dataclass(frozen=True)
class CursorSpec:
    """Declarative cursor definition in logical 32x32 coordinates."""

    tool_id: str
    icon_name: str
    hotspot: Tuple[int, int]
    badge: CursorBadge = CursorBadge.NONE


LOGICAL_CURSOR_SIZE = 32

TOOL_CURSOR_SPECS: Dict[str, CursorSpec] = {
    "select": CursorSpec("select", "SP_Select.svg", (4, 3)),
    "line": CursorSpec("line", "SP_Line.svg", (9, 20)),
    "rectangle": CursorSpec("rectangle", "SP_Rectangle.svg", (5, 25)),
    "rotated_rectangle": CursorSpec("rotated_rectangle", "SP_RotatedRectangle.svg", (6, 25)),
    "circle": CursorSpec("circle", "SP_Circle.svg", (16, 16)),
    "arc": CursorSpec("arc", "SP_Arc2Pt.svg", (5, 23)),
    "arc_3pt": CursorSpec("arc_3pt", "SP_Arc3Pt.svg", (5, 23)),
    "polygon": CursorSpec("polygon", "SP_Polygon.svg", (16, 16)),
    "offset": CursorSpec("offset", "SP_Offset.svg", (16, 16)),
    "draw_on_surface": CursorSpec("draw_on_surface", "SP_DrawOnSurface.svg", (15, 15)),
    "push_pull": CursorSpec("push_pull", "SP_PushPull.svg", (16, 4)),
    "eraser": CursorSpec("eraser", "SP_Eraser.svg", (10, 22)),
    "move": CursorSpec("move", "SP_Move.svg", (16, 16)),
    "rotate": CursorSpec("rotate", "SP_Rotate.svg", (16, 18)),
    "scale": CursorSpec("scale", "SP_Scale.svg", (24, 8)),
    "follow_me": CursorSpec("follow_me", "SP_FollowMe.svg", (23, 9)),
    "fillet": CursorSpec("fillet", "SP_Fillet.svg", (12, 12)),
    "chamfer": CursorSpec("chamfer", "SP_Chamfer.svg", (12, 12)),
    "shell_offset": CursorSpec("shell_offset", "SP_ShellOffset.svg", (16, 13)),
    "boolean_union": CursorSpec("boolean_union", "SP_BooleanUnion.svg", (16, 16)),
    "boolean_subtract": CursorSpec("boolean_subtract", "SP_BooleanSubtract.svg", (16, 16)),
    "boolean_intersect": CursorSpec("boolean_intersect", "SP_BooleanIntersect.svg", (16, 16)),
    "boolean_trim": CursorSpec("boolean_trim", "SP_BooleanTrim.svg", (16, 16)),
    "tape": CursorSpec("tape", "SP_TapeMeasure.svg", (6, 25)),
    "protractor": CursorSpec("protractor", "SP_Protractor.svg", (16, 24)),
    "dimension": CursorSpec("dimension", "SP_Dimension3D.svg", (16, 12)),
    "paint": CursorSpec("paint", "SP_PaintBucket.svg", (25, 25)),
}


def _clamp_hotspot(hotspot: Tuple[int, int]) -> Tuple[int, int]:
    hx = max(0, min(LOGICAL_CURSOR_SIZE - 1, int(hotspot[0])))
    hy = max(0, min(LOGICAL_CURSOR_SIZE - 1, int(hotspot[1])))
    return (hx, hy)


def _draw_badge(painter: Any, qt_core: Any, qt_gui: Any, badge: CursorBadge, size: int) -> None:
    if badge == CursorBadge.NONE:
        return
    r = max(5, int(round(size * 0.2)))
    cx = size - r - 1
    cy = size - r - 1

    bg_map = {
        CursorBadge.COPY: "#10B981",
        CursorBadge.LOCK: "#F59E0B",
        CursorBadge.EYEDROPPER: "#8B5CF6",
        CursorBadge.SMOOTH: "#0EA5E9",
    }
    bg_hex = bg_map.get(badge, "#0284C7")
    painter.setPen(qt_gui.QPen(qt_gui.QColor("#0F172A"), 1.5))
    painter.setBrush(qt_gui.QBrush(qt_gui.QColor(bg_hex)))
    painter.drawEllipse(qt_core.QPoint(cx, cy), r, r)

    glyph_pen = qt_gui.QPen(qt_gui.QColor("#F8FAFC"), 1.6)
    glyph_pen.setCapStyle(qt_core.Qt.RoundCap)
    painter.setPen(glyph_pen)
    arm = max(2, r - 2)
    if badge == CursorBadge.COPY:
        painter.drawLine(cx - arm, cy, cx + arm, cy)
        painter.drawLine(cx, cy - arm, cx, cy + arm)
    elif badge == CursorBadge.LOCK:
        painter.drawRect(cx - arm + 1, cy - 1, (arm - 1) * 2, arm)
    elif badge == CursorBadge.EYEDROPPER:
        painter.drawLine(cx - arm + 1, cy + arm - 1, cx + arm - 1, cy - arm + 1)
    elif badge == CursorBadge.SMOOTH:
        painter.drawLine(cx - arm, cy, cx + arm, cy)


class CursorManager:
    """Renders, caches, and applies contextual 3D viewport cursors (headless-safe)."""

    def __init__(self) -> None:
        self.active_tool_id: Optional[str] = None
        self.active_badge: CursorBadge = CursorBadge.NONE
        self._cache: Dict[Tuple[str, CursorBadge, int], Any] = {}

    def get_spec(self, tool_id: str) -> CursorSpec:
        return TOOL_CURSOR_SPECS.get(tool_id, TOOL_CURSOR_SPECS["select"])

    def set_badge(self, badge: CursorBadge) -> CursorBadge:
        self.active_badge = badge
        return self.active_badge

    def clear_cache(self) -> None:
        self._cache.clear()

    def render_cursor(
        self,
        tool_id: str,
        badge: Optional[CursorBadge] = None,
        dpr: float = 1.0,
    ) -> Any:
        """Render and cache a HiDPI QCursor when QApplication is running; else return None."""
        resolved_badge = self.active_badge if badge is None else badge
        dpr_val = max(1.0, float(dpr or 1.0))
        cache_key = (tool_id, resolved_badge, int(round(dpr_val * 10)))
        if cache_key in self._cache:
            return self._cache[cache_key]

        try:
            from PySide6 import QtCore, QtGui, QtWidgets  # type: ignore

            if QtWidgets.QApplication.instance() is None:
                return None

            spec = self.get_spec(tool_id)
            icon_path = get_icon_path(spec.icon_name)
            px_size = max(LOGICAL_CURSOR_SIZE, int(round(LOGICAL_CURSOR_SIZE * dpr_val)))
            pixmap = QtGui.QPixmap(px_size, px_size)
            pixmap.fill(QtCore.Qt.transparent)

            painter = QtGui.QPainter(pixmap)
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            rendered = False
            if icon_path:
                try:
                    from PySide6 import QtSvg  # type: ignore

                    renderer = QtSvg.QSvgRenderer(icon_path)
                    if renderer.isValid():
                        renderer.render(painter, QtCore.QRectF(0, 0, px_size, px_size))
                        rendered = True
                except Exception:
                    rendered = False
                if not rendered:
                    QtGui.QIcon(icon_path).paint(painter, 0, 0, px_size, px_size)
            if resolved_badge != CursorBadge.NONE:
                _draw_badge(painter, QtCore, QtGui, resolved_badge, px_size)
            painter.end()

            pixmap.setDevicePixelRatio(dpr_val)
            hx, hy = _clamp_hotspot(spec.hotspot)
            cursor = QtGui.QCursor(pixmap, hx, hy)
            self._cache[cache_key] = cursor
            return cursor
        except Exception:
            return None

    def apply_to_viewport(
        self,
        viewport_widget: Any,
        tool_id: str,
        badge: Optional[CursorBadge] = None,
    ) -> bool:
        """Apply contextual cursor exclusively to the 3D viewport widget."""
        self.active_tool_id = tool_id
        if badge is not None:
            self.active_badge = badge
        if viewport_widget is None or not hasattr(viewport_widget, "setCursor"):
            return False

        dpr = 1.0
        if hasattr(viewport_widget, "devicePixelRatioF"):
            try:
                dpr = float(viewport_widget.devicePixelRatioF() or 1.0)
            except Exception:
                dpr = 1.0
        cursor = self.render_cursor(tool_id, badge=self.active_badge, dpr=dpr)
        if cursor is None:
            return False
        viewport_widget.setCursor(cursor)
        return True

    def update_badge_on_viewport(self, viewport_widget: Any, badge: CursorBadge) -> bool:
        """Update modifier badge for the currently active tool."""
        self.active_badge = badge
        if not self.active_tool_id:
            return False
        return self.apply_to_viewport(viewport_widget, self.active_tool_id, badge=badge)

    def restore_viewport(self, viewport_widget: Any) -> None:
        """Restore default cursor on the 3D viewport widget."""
        self.active_tool_id = None
        self.active_badge = CursorBadge.NONE
        if viewport_widget is not None and hasattr(viewport_widget, "unsetCursor"):
            try:
                viewport_widget.unsetCursor()
            except Exception:
                pass
