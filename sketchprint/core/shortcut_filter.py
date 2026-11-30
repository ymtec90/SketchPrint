"""Viewport-isolated 1-key shortcut router and PySide6 QEventFilter (PRD Section 7.2)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Dict, Optional

# Exact 1-key tool shortcut map (PRD Section 7.2)
SHORTCUT_MAP: Dict[str, str] = {
    "Space": "select",
    "L": "line",
    "R": "rectangle",
    "C": "circle",
    "A": "arc",
    "F": "offset",
    "P": "push_pull",
    "M": "move",
    "Q": "rotate",
    "S": "scale",
    "E": "eraser",
    "T": "tape",
    "B": "paint",
    "G": "make_component",
}

VCB_STARTER_CHARS = set("0123456789-*/.,;")
VCB_CONTINUATION_CHARS = set("mcinftrdegkuxys\"'\u00b0 ")
ARROW_KEYS = {
    "Left": "left",
    "Right": "right",
    "Up": "up",
    "Down": "down",
}


class RouterActionType(Enum):
    ACTIVATE_TOOL = "activate_tool"
    VCB_CHAR = "vcb_char"
    VCB_BACKSPACE = "vcb_backspace"
    VCB_COMMIT = "vcb_commit"
    VCB_CLEAR = "vcb_clear"
    TOOL_ESCAPE = "tool_escape"
    SHIFT_LOCK = "shift_lock"
    ARROW_LOCK = "arrow_lock"


@dataclass(frozen=True)
class RouterAction:
    action_type: RouterActionType
    payload: str = ""
    is_press: bool = True


@dataclass(frozen=True)
class FocusContext:
    in_viewport: bool
    in_text_input: bool = False
    in_tree_view: bool = False
    modal_active: bool = False


@dataclass(frozen=True)
class KeyEventInfo:
    key: str
    text: str = ""
    ctrl: bool = False
    alt: bool = False
    shift: bool = False
    meta: bool = False
    is_press: bool = True


class ShortcutRouter:
    """Headless key routing logic enforcing viewport isolation and VCB priority."""

    def route_key(
        self,
        event: KeyEventInfo,
        focus: FocusContext,
        vcb_buffer_non_empty: bool,
        tool_active: bool,
        tool_accepts_vcb: bool = True,
    ) -> Optional[RouterAction]:
        if (
            not focus.in_viewport
            or focus.in_tree_view
            or focus.in_text_input
            or focus.modal_active
        ):
            return None

        # Shift lock tracking (press & release) when a tool is active
        if event.key == "Shift":
            if tool_active:
                return RouterAction(
                    RouterActionType.SHIFT_LOCK,
                    payload="down" if event.is_press else "up",
                    is_press=event.is_press,
                )
            return None

        if not event.is_press:
            return None

        # Never intercept Ctrl/Cmd shortcuts (Undo, Copy, Save, etc.)
        if event.ctrl or event.meta:
            return None

        # Arrow locks when tool active
        if event.key in ARROW_KEYS:
            if tool_active:
                return RouterAction(
                    RouterActionType.ARROW_LOCK,
                    payload=ARROW_KEYS[event.key],
                )
            return None

        # Escape clears non-empty VCB buffer first, otherwise escapes tool stage
        if event.key in ("Esc", "Escape"):
            if vcb_buffer_non_empty:
                return RouterAction(RouterActionType.VCB_CLEAR)
            return RouterAction(RouterActionType.TOOL_ESCAPE)

        # Enter/Return commits non-empty VCB buffer
        if event.key in ("Return", "Enter"):
            if vcb_buffer_non_empty:
                return RouterAction(RouterActionType.VCB_COMMIT)
            return None

        # Backspace edits active VCB buffer
        if event.key == "Backspace":
            if vcb_buffer_non_empty:
                return RouterAction(RouterActionType.VCB_BACKSPACE)
            return None

        ch = event.text
        if ch and tool_accepts_vcb and tool_active:
            if ch in VCB_STARTER_CHARS:
                return RouterAction(RouterActionType.VCB_CHAR, payload=ch)
            if vcb_buffer_non_empty and ch.lower() in VCB_CONTINUATION_CHARS:
                return RouterAction(RouterActionType.VCB_CHAR, payload=ch)

        # 1-key tool shortcuts only when VCB buffer is empty and no Alt modifier
        if not vcb_buffer_non_empty and not event.alt:
            normalized_key = "Space" if event.key == " " else event.key
            if normalized_key in SHORTCUT_MAP:
                return RouterAction(
                    RouterActionType.ACTIVATE_TOOL,
                    payload=SHORTCUT_MAP[normalized_key],
                )
            upper_text = event.text.upper() if len(event.text) == 1 else ""
            if upper_text in SHORTCUT_MAP:
                return RouterAction(
                    RouterActionType.ACTIVATE_TOOL,
                    payload=SHORTCUT_MAP[upper_text],
                )

        return None


def _is_text_input_widget(widget: Any) -> bool:
    if widget is None:
        return False
    cls_name = type(widget).__name__
    return cls_name in {
        "QLineEdit",
        "QTextEdit",
        "QPlainTextEdit",
        "QSpinBox",
        "QDoubleSpinBox",
        "QComboBox",
    }


def _is_tree_view_widget(widget: Any) -> bool:
    cur = widget
    while cur is not None:
        cls_name = type(cur).__name__
        obj_name = cur.objectName() if hasattr(cur, "objectName") else ""
        if "Tree" in cls_name or "TreeView" in obj_name:
            return True
        cur = cur.parent() if hasattr(cur, "parent") else None
    return False


class ViewportShortcutFilter:
    """PySide6 QObject eventFilter installed exclusively on the 3D viewport widget."""

    def __init__(
        self,
        router: Optional[ShortcutRouter] = None,
        on_action: Optional[Callable[[RouterAction], bool]] = None,
        has_vcb_buffer: Optional[Callable[[], bool]] = None,
        is_tool_active: Optional[Callable[[], bool]] = None,
        does_tool_accept_vcb: Optional[Callable[[], bool]] = None,
    ) -> None:
        self.router = router or ShortcutRouter()
        self._on_action = on_action
        self._has_vcb_buffer = has_vcb_buffer or (lambda: False)
        self._is_tool_active = is_tool_active or (lambda: True)
        self._does_tool_accept_vcb = does_tool_accept_vcb or (lambda: True)
        self._viewport_widget: Any = None
        self._qt_filter: Any = None

    def install_on_viewport(self, viewport_widget: Any) -> bool:
        """Install Qt eventFilter on the given 3D viewport widget."""
        if viewport_widget is None:
            return False
        self.remove_from_viewport()

        from PySide6 import QtCore, QtGui, QtWidgets  # type: ignore

        parent_filter = self

        class _QtViewportFilter(QtCore.QObject):
            def eventFilter(self, obj: Any, event: Any) -> bool:  # noqa: N802
                etype = event.type()
                if etype not in (QtCore.QEvent.KeyPress, QtCore.QEvent.KeyRelease):
                    return False

                focus_w = QtWidgets.QApplication.focusWidget()
                modal_w = QtWidgets.QApplication.activeModalWidget()
                in_vp = (
                    focus_w is viewport_widget
                    or (
                        focus_w is not None
                        and hasattr(viewport_widget, "isAncestorOf")
                        and viewport_widget.isAncestorOf(focus_w)
                    )
                )
                ctx = FocusContext(
                    in_viewport=in_vp,
                    in_text_input=_is_text_input_widget(focus_w),
                    in_tree_view=_is_tree_view_widget(focus_w),
                    modal_active=modal_w is not None,
                )

                mods = event.modifiers()
                key_name = parent_filter._qt_key_to_name(event.key(), QtCore.Qt)
                info = KeyEventInfo(
                    key=key_name,
                    text=event.text() or "",
                    ctrl=bool(mods & QtCore.Qt.ControlModifier),
                    alt=bool(mods & QtCore.Qt.AltModifier),
                    shift=bool(mods & QtCore.Qt.ShiftModifier),
                    meta=bool(mods & QtCore.Qt.MetaModifier),
                    is_press=(etype == QtCore.QEvent.KeyPress),
                )
                action = parent_filter.router.route_key(
                    info,
                    focus=ctx,
                    vcb_buffer_non_empty=parent_filter._has_vcb_buffer(),
                    tool_active=parent_filter._is_tool_active(),
                    tool_accepts_vcb=parent_filter._does_tool_accept_vcb(),
                )
                if action is None or parent_filter._on_action is None:
                    return False
                if isinstance(event, QtGui.QKeyEvent):
                    handled = bool(parent_filter._on_action(action))
                    return handled
                return False

        self._qt_filter = _QtViewportFilter(viewport_widget)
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

    @staticmethod
    def _qt_key_to_name(key: int, qt_enum: Any) -> str:
        mapping = {
            qt_enum.Key_Space: "Space",
            qt_enum.Key_Shift: "Shift",
            qt_enum.Key_Left: "Left",
            qt_enum.Key_Right: "Right",
            qt_enum.Key_Up: "Up",
            qt_enum.Key_Down: "Down",
            qt_enum.Key_Escape: "Escape",
            qt_enum.Key_Return: "Return",
            qt_enum.Key_Enter: "Enter",
            qt_enum.Key_Backspace: "Backspace",
        }
        if key in mapping:
            return mapping[key]
        if qt_enum.Key_A <= key <= qt_enum.Key_Z:
            return chr(ord("A") + (key - qt_enum.Key_A))
        return ""
