"""Interactive tool state machine and ToolManager (PRD Section 8.2)."""

from __future__ import annotations

from enum import Enum
from typing import Any, Callable, Dict, Optional

from sketchprint.core.shortcut_filter import RouterAction, RouterActionType
from sketchprint.core.transactions import PostAdjustSession, TransactionManager
from sketchprint.core.vcb_parser import VCBParseError, VCBValue, parse_vcb
from sketchprint.inference.raycaster import CameraRay
from sketchprint.inference.snap_engine import SnapEngine
from sketchprint.inference.snap_types import SnapResult, Vec3
from sketchprint.inference.spatial_index import SpatialIndex
from sketchprint.viewport.overlay_manager import OverlayManager


class ToolState(Enum):
    IDLE = "idle"
    PICK_ORIGIN = "pick_origin"
    DRAGGING_PREVIEW = "dragging_preview"
    COMMITTED_POST_ADJUST = "committed_post_adjust"


class InteractiveTool:
    """Base state machine for SketchPrint interactive viewport tools."""

    tool_id: str = "base"
    transaction_name: str = "SketchPrint Operation"
    vcb_label: str = "Medida:"
    vcb_mode: Optional[str] = "length"
    accepts_vcb: bool = True
    status_hint: str = ""

    def __init__(
        self,
        snap_engine: Optional[SnapEngine] = None,
        overlay_manager: Optional[OverlayManager] = None,
        tx_manager: Optional[TransactionManager] = None,
        vcb_display_cb: Optional[Callable[[str, str], None]] = None,
        status_cb: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.snap_engine = snap_engine or SnapEngine(SpatialIndex())
        self.overlay_manager = overlay_manager or OverlayManager()
        self.tx_manager = tx_manager or TransactionManager()
        self._vcb_display_cb = vcb_display_cb
        self._status_cb = status_cb

        self.state: ToolState = ToolState.IDLE
        self.doc: Any = None
        self.origin_point: Optional[Vec3] = None
        self.current_snap: Optional[SnapResult] = None
        self.post_adjust_session: Optional[PostAdjustSession] = None

    def activate(self, doc: Any = None, scene_graph: Any = None) -> None:
        self.doc = doc
        self.origin_point = None
        self.current_snap = None
        self.snap_engine.clear_locks()
        self.overlay_manager.attach(scene_graph)
        self.state = ToolState.PICK_ORIGIN
        self._notify_vcb(self.vcb_label, "")
        self._notify_status(self.status_hint)

    def deactivate(self) -> None:
        try:
            if self.post_adjust_session is not None:
                self.post_adjust_session.close()
                self.post_adjust_session = None
            if self.tx_manager.is_open:
                self.tx_manager.abort_transaction(self.doc)
            self.snap_engine.clear_locks()
            self.origin_point = None
            self.current_snap = None
            self.state = ToolState.IDLE
        finally:
            self.overlay_manager.detach()

    def _notify_vcb(self, label: str, value: str) -> None:
        if self._vcb_display_cb is not None:
            self._vcb_display_cb(label, value)

    def _notify_status(self, message: str) -> None:
        if self._status_cb is not None:
            self._status_cb(message)

    def on_mouse_move(
        self,
        ray: CameraRay,
        timestamp_ms: Optional[float] = None,
        modifiers: Optional[Dict[str, bool]] = None,
    ) -> SnapResult:
        snap = self.snap_engine.snap(
            ray=ray,
            origin=self.origin_point,
            timestamp_ms=timestamp_ms,
        )
        self.current_snap = snap
        if self.overlay_manager.is_attached:
            self.overlay_manager.set_snap_result(snap, origin=self.origin_point)
        if self.state == ToolState.DRAGGING_PREVIEW:
            self.update_preview(snap, modifiers=modifiers)
        return snap

    def on_mouse_press(
        self,
        button: str,
        ray: CameraRay,
        modifiers: Optional[Dict[str, bool]] = None,
        timestamp_ms: Optional[float] = None,
    ) -> None:
        if button != "left":
            return
        snap = self.on_mouse_move(ray, timestamp_ms=timestamp_ms, modifiers=modifiers)
        if self.state in (ToolState.PICK_ORIGIN, ToolState.COMMITTED_POST_ADJUST):
            if self.post_adjust_session is not None:
                self.post_adjust_session.close()
                self.post_adjust_session = None
            self.origin_point = snap.point
            self.state = ToolState.DRAGGING_PREVIEW
            self.on_drag_start(snap, modifiers=modifiers)
        elif self.state == ToolState.DRAGGING_PREVIEW:
            params = self.build_commit_params(snap, modifiers=modifiers)
            self._execute_commit(params)

    def on_key_press(self, key: str, modifiers: Optional[Dict[str, bool]] = None) -> bool:
        if key == "Shift":
            self.snap_engine.set_shift_lock(True, self.current_snap, origin=self.origin_point)
            return True
        if key in ("Left", "Right", "Up", "Down"):
            self.snap_engine.toggle_arrow_lock(key.lower(), origin=self.origin_point)
            return True
        if key in ("Esc", "Escape"):
            self.on_escape()
            return True
        return False

    def on_key_release(self, key: str, modifiers: Optional[Dict[str, bool]] = None) -> bool:
        if key == "Shift":
            self.snap_engine.set_shift_lock(False, self.current_snap, origin=self.origin_point)
            return True
        return False

    def on_escape(self) -> None:
        if self.tx_manager.is_open:
            self.tx_manager.abort_transaction(self.doc)
        self.snap_engine.clear_locks()
        self.overlay_manager.clear_preview()
        if self.state == ToolState.DRAGGING_PREVIEW:
            self.origin_point = None
            self.state = ToolState.PICK_ORIGIN
        elif self.state == ToolState.COMMITTED_POST_ADJUST:
            if self.post_adjust_session is not None:
                self.post_adjust_session.close()
                self.post_adjust_session = None
            self.origin_point = None
            self.state = ToolState.PICK_ORIGIN
        elif self.state == ToolState.PICK_ORIGIN:
            if self.snap_engine.from_points:
                self.snap_engine.clear_from_points()
            else:
                self.overlay_manager.clear()
                self.state = ToolState.IDLE

    def parse_vcb_input(self, raw_text: str) -> VCBValue:
        return parse_vcb(raw_text, expected_mode=self.vcb_mode)

    def on_vcb_commit(self, raw_text: str) -> Any:
        if not self.accepts_vcb:
            raise VCBParseError("Active tool does not accept VCB input")
        parsed = self.parse_vcb_input(raw_text)
        if self.state == ToolState.DRAGGING_PREVIEW:
            params = self.build_commit_params_from_vcb(parsed)
            return self._execute_commit(params)
        if (
            self.state == ToolState.COMMITTED_POST_ADJUST
            and self.post_adjust_session is not None
            and self.post_adjust_session.active
        ):
            new_params = self.build_post_adjust_params(parsed, self.post_adjust_session.last_params)
            result = self.post_adjust_session.reapply(new_params)
            self._notify_vcb(self.vcb_label, raw_text.strip())
            return result
        raise VCBParseError("Start an operation before committing a VCB value")

    def _execute_commit(self, params: Any) -> Any:
        has_custom_rollback = type(self).rollback_operation is not InteractiveTool.rollback_operation
        session = PostAdjustSession(
            doc=self.doc,
            name=self.transaction_name,
            apply_fn=self.apply_operation,
            rollback_fn=self.rollback_operation if has_custom_rollback else None,
            tx_manager=self.tx_manager,
        )
        try:
            result = session.commit_initial(params)
        except Exception:
            self.overlay_manager.clear_preview()
            self.snap_engine.clear_locks()
            self.origin_point = None
            self.state = ToolState.PICK_ORIGIN
            raise
        self.post_adjust_session = session
        self.overlay_manager.clear_preview()
        self.snap_engine.clear_locks()
        self.origin_point = None
        self.state = ToolState.COMMITTED_POST_ADJUST
        return result

    # Hooks for concrete tools
    def on_drag_start(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> None:
        pass

    def update_preview(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> None:
        pass

    def build_commit_params(self, snap: SnapResult, modifiers: Optional[Dict[str, bool]] = None) -> Any:
        return {"origin": self.origin_point, "target": snap.point}

    def build_commit_params_from_vcb(self, vcb_value: VCBValue) -> Any:
        return {"origin": self.origin_point, "vcb": vcb_value}

    def build_post_adjust_params(self, vcb_value: VCBValue, previous_params: Any) -> Any:
        updated = dict(previous_params) if isinstance(previous_params, dict) else {}
        updated["vcb"] = vcb_value
        return updated

    def apply_operation(self, params: Any) -> Any:
        return params

    def rollback_operation(self) -> None:
        pass


class ToolManager:
    """Registry and coordinator linking ShortcutRouter, VCB, and active InteractiveTool."""

    def __init__(self, vcb_widget: Any = None, status_cb: Optional[Callable[[str], None]] = None) -> None:
        self._factories: Dict[str, Callable[[], InteractiveTool]] = {}
        self.active_tool: Optional[InteractiveTool] = None
        self.active_tool_id: Optional[str] = None
        self._vcb_widget = vcb_widget
        self._status_cb = status_cb
        self._vcb_buffer: str = ""

    def register_tool(self, tool_id: str, factory: Callable[[], InteractiveTool]) -> None:
        self._factories[tool_id] = factory

    def has_tool(self, tool_id: str) -> bool:
        return tool_id in self._factories

    def activate_tool(
        self,
        tool_id: str,
        doc: Any = None,
        scene_graph: Any = None,
    ) -> Optional[InteractiveTool]:
        if tool_id not in self._factories:
            return None
        self.deactivate_current()
        tool = self._factories[tool_id]()
        tool.activate(doc=doc, scene_graph=scene_graph)
        self.active_tool = tool
        self.active_tool_id = tool_id
        self.clear_vcb_buffer()
        if self._vcb_widget is not None:
            self._vcb_widget.set_label(tool.vcb_label)
        return tool

    def deactivate_current(self) -> None:
        self.clear_vcb_buffer()
        if self.active_tool is not None:
            try:
                self.active_tool.deactivate()
            finally:
                self.active_tool = None
                self.active_tool_id = None

    @property
    def vcb_buffer(self) -> str:
        if self._vcb_widget is not None:
            return self._vcb_widget.get_buffer()
        return self._vcb_buffer

    def has_vcb_buffer(self) -> bool:
        return len(self.vcb_buffer) > 0

    def clear_vcb_buffer(self) -> None:
        self._vcb_buffer = ""
        if self._vcb_widget is not None:
            self._vcb_widget.clear_buffer()

    def handle_router_action(
        self,
        action: RouterAction,
        doc: Any = None,
        scene_graph: Any = None,
    ) -> bool:
        atype = action.action_type
        if atype == RouterActionType.ACTIVATE_TOOL:
            return self.activate_tool(action.payload, doc=doc, scene_graph=scene_graph) is not None

        if atype == RouterActionType.VCB_CHAR:
            self._vcb_buffer += action.payload
            if self._vcb_widget is not None:
                self._vcb_widget.feed_char(action.payload)
            return True

        if atype == RouterActionType.VCB_BACKSPACE:
            self._vcb_buffer = self._vcb_buffer[:-1]
            if self._vcb_widget is not None:
                self._vcb_widget.backspace()
            return True

        if atype == RouterActionType.VCB_CLEAR:
            self.clear_vcb_buffer()
            return True

        if atype == RouterActionType.VCB_COMMIT:
            raw = self.vcb_buffer
            if not raw or self.active_tool is None:
                return False
            try:
                self.active_tool.on_vcb_commit(raw)
                self.clear_vcb_buffer()
                return True
            except VCBParseError as exc:
                if self._vcb_widget is not None and hasattr(self._vcb_widget, "show_error"):
                    self._vcb_widget.show_error(str(exc))
                if self._status_cb is not None:
                    self._status_cb(f"VCB: {exc}")
                return True

        if atype == RouterActionType.SHIFT_LOCK and self.active_tool is not None:
            if action.is_press:
                return self.active_tool.on_key_press("Shift")
            return self.active_tool.on_key_release("Shift")

        if atype == RouterActionType.ARROW_LOCK and self.active_tool is not None:
            key_map = {"left": "Left", "right": "Right", "up": "Up", "down": "Down"}
            return self.active_tool.on_key_press(key_map.get(action.payload, action.payload))

        if atype == RouterActionType.TOOL_ESCAPE and self.active_tool is not None:
            self.active_tool.on_escape()
            return True

        return False
