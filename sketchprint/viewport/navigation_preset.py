"""Optional SketchUp Navigation viewport preset (PRD Section 7.3, headless-safe core)."""

from __future__ import annotations

import math
from enum import Enum
from typing import Any, Optional, Tuple


class NavigationPreset(Enum):
    FREECAD = "freecad"
    SKETCHUP = "sketchup"


class NavigationAction(Enum):
    NONE = "none"
    ORBIT = "orbit"
    PAN = "pan"
    ZOOM = "zoom"
    ZOOM_EXTENTS = "zoom_extents"


def parse_navigation_preset(value: str) -> NavigationPreset:
    if str(value or "").strip().lower() == NavigationPreset.SKETCHUP.value:
        return NavigationPreset.SKETCHUP
    return NavigationPreset.FREECAD


class SketchUpNavigationController:
    """Non-destructive SketchUp camera navigation filter scoped to the active 3D viewport."""

    def __init__(self, preset: str | NavigationPreset = NavigationPreset.FREECAD) -> None:
        self.preset: NavigationPreset = (
            preset if isinstance(preset, NavigationPreset) else parse_navigation_preset(preset)
        )
        self._viewport_widget: Any = None
        self._qt_filter: Any = None
        self._middle_pressed: bool = False
        self._last_pos: Optional[Tuple[int, int]] = None

    def set_preset(self, preset: str | NavigationPreset) -> NavigationPreset:
        self.preset = (
            preset if isinstance(preset, NavigationPreset) else parse_navigation_preset(preset)
        )
        if self.preset != NavigationPreset.SKETCHUP:
            self._middle_pressed = False
            self._last_pos = None
        return self.preset

    def is_sketchup_mode(self) -> bool:
        return self.preset == NavigationPreset.SKETCHUP

    def classify_input(
        self,
        event_kind: str,
        button: str = "",
        shift: bool = False,
        key: str = "",
        wheel_delta: int = 0,
    ) -> NavigationAction:
        """Pure state classifier for SketchUp Navigation (Orbit/Pan/Zoom/Zoom Extents)."""
        if not self.is_sketchup_mode():
            return NavigationAction.NONE

        kind = (event_kind or "").strip().lower()
        btn = (button or "").strip().lower()

        if kind in ("mouse_move", "mouse_drag", "middle_drag") and btn == "middle":
            return NavigationAction.PAN if shift else NavigationAction.ORBIT

        if kind == "wheel" and wheel_delta != 0:
            return NavigationAction.ZOOM

        if kind == "key_press" and shift and (key or "").strip().upper() == "Z":
            return NavigationAction.ZOOM_EXTENTS

        return NavigationAction.NONE

    @staticmethod
    def apply_zoom_extents(view: Any = None, has_selection: bool = False) -> bool:
        """Frame selected entities or the entire scene inside the active 3D view."""
        try:
            if has_selection:
                import FreeCADGui  # type: ignore

                if hasattr(FreeCADGui, "SendMsgToActiveView"):
                    FreeCADGui.SendMsgToActiveView("ViewSelection")
                    return True
            if view is None:
                import FreeCAD  # type: ignore

                if getattr(FreeCAD, "GuiUp", False):
                    import FreeCADGui  # type: ignore

                    gdoc = getattr(FreeCADGui, "ActiveDocument", None)
                    view = getattr(gdoc, "ActiveView", None) if gdoc is not None else None
            if view is not None and hasattr(view, "fitAll"):
                view.fitAll()
                return True
        except Exception:
            pass
        return False

    @staticmethod
    def _apply_camera_action(action: NavigationAction, dx: float = 0.0, dy: float = 0.0, wheel_delta: int = 0) -> None:
        try:
            import FreeCAD  # type: ignore

            if not getattr(FreeCAD, "GuiUp", False):
                return
            import FreeCADGui  # type: ignore

            gdoc = getattr(FreeCADGui, "ActiveDocument", None)
            view = getattr(gdoc, "ActiveView", None) if gdoc is not None else None
            if view is None or not hasattr(view, "getCameraNode"):
                return
            cam = view.getCameraNode()
            if cam is None:
                return
            from pivy import coin  # type: ignore

            pos = cam.position.getValue()
            orient = cam.orientation.getValue()
            focal = float(cam.focalDistance.getValue()) if hasattr(cam, "focalDistance") else 100.0

            if action == NavigationAction.ORBIT:
                center = coin.SbVec3f(pos[0], pos[1], pos[2]) + orient.multVec(coin.SbVec3f(0, 0, -focal))
                yaw = coin.SbRotation(coin.SbVec3f(0, 0, 1), -dx * 0.008)
                right = orient.multVec(coin.SbVec3f(1, 0, 0))
                pitch = coin.SbRotation(right, -dy * 0.008)
                rot = yaw * pitch
                rel = coin.SbVec3f(pos[0], pos[1], pos[2]) - center
                new_pos = center + rot.multVec(rel)
                cam.position.setValue(new_pos)
                cam.orientation.setValue(orient * rot)
            elif action == NavigationAction.PAN:
                scale = max(0.05, focal * 0.002)
                right = orient.multVec(coin.SbVec3f(1, 0, 0))
                up = orient.multVec(coin.SbVec3f(0, 1, 0))
                shift_vec = right * (-dx * scale) + up * (dy * scale)
                cam.position.setValue(coin.SbVec3f(pos[0], pos[1], pos[2]) + shift_vec)
            elif action == NavigationAction.ZOOM:
                factor = math.pow(0.88, wheel_delta / 120.0)
                if hasattr(cam, "height"):
                    cam.height.setValue(max(0.1, float(cam.height.getValue()) * factor))
                else:
                    forward = orient.multVec(coin.SbVec3f(0, 0, -1))
                    step = focal * (1.0 - factor)
                    cam.position.setValue(coin.SbVec3f(pos[0], pos[1], pos[2]) + forward * step)
                    if hasattr(cam, "focalDistance"):
                        cam.focalDistance.setValue(max(1.0, focal * factor))
        except Exception:
            pass

    def install_on_viewport(self, viewport_widget: Any) -> bool:
        """Install Qt viewport filter without altering global FreeCAD navigation settings."""
        if viewport_widget is None:
            return False
        self.remove_from_viewport()

        from PySide6 import QtCore  # type: ignore

        controller = self

        class _SketchUpNavFilter(QtCore.QObject):
            def eventFilter(self, obj: Any, event: Any) -> bool:  # noqa: N802
                if not controller.is_sketchup_mode():
                    return False

                etype = event.type()
                mods = event.modifiers() if hasattr(event, "modifiers") else QtCore.Qt.NoModifier
                shift_down = bool(mods & QtCore.Qt.ShiftModifier)

                if etype == QtCore.QEvent.MouseButtonPress:
                    if event.button() == QtCore.Qt.MiddleButton:
                        controller._middle_pressed = True
                        pos = event.position() if hasattr(event, "position") else event.pos()
                        controller._last_pos = (int(pos.x()), int(pos.y()))
                        return True
                elif etype == QtCore.QEvent.MouseButtonRelease:
                    if event.button() == QtCore.Qt.MiddleButton:
                        controller._middle_pressed = False
                        controller._last_pos = None
                        return True
                elif etype == QtCore.QEvent.MouseMove and controller._middle_pressed:
                    pos = event.position() if hasattr(event, "position") else event.pos()
                    cur = (int(pos.x()), int(pos.y()))
                    prev = controller._last_pos or cur
                    dx = float(cur[0] - prev[0])
                    dy = float(cur[1] - prev[1])
                    controller._last_pos = cur
                    action = controller.classify_input(
                        "mouse_move",
                        button="middle",
                        shift=shift_down,
                    )
                    if action in (NavigationAction.ORBIT, NavigationAction.PAN):
                        controller._apply_camera_action(action, dx=dx, dy=dy)
                        return True
                elif etype == QtCore.QEvent.Wheel:
                    delta = event.angleDelta().y() if hasattr(event, "angleDelta") else 0
                    action = controller.classify_input("wheel", wheel_delta=int(delta))
                    if action == NavigationAction.ZOOM:
                        controller._apply_camera_action(action, wheel_delta=int(delta))
                        return True
                elif etype == QtCore.QEvent.KeyPress:
                    key_text = "Z" if event.key() == QtCore.Qt.Key_Z else ""
                    action = controller.classify_input("key_press", shift=shift_down, key=key_text)
                    if action == NavigationAction.ZOOM_EXTENTS:
                        has_sel = False
                        try:
                            import FreeCADGui  # type: ignore

                            has_sel = bool(FreeCADGui.Selection.getSelection())
                        except Exception:
                            has_sel = False
                        controller.apply_zoom_extents(has_selection=has_sel)
                        return True
                return False

        self._qt_filter = _SketchUpNavFilter(viewport_widget)
        viewport_widget.installEventFilter(self._qt_filter)
        self._viewport_widget = viewport_widget
        return True

    def remove_from_viewport(self) -> None:
        if self._viewport_widget is not None and self._qt_filter is not None:
            try:
                self._viewport_widget.removeEventFilter(self._qt_filter)
            except Exception:
                pass
        self._viewport_widget = None
        self._qt_filter = None
        self._middle_pressed = False
        self._last_pos = None
