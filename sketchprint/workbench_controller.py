"""Workbench lifecycle coordinator for SketchPrint v2.0."""

from __future__ import annotations

from typing import Any, Optional

from sketchprint.core.preferences import get_preferences
from sketchprint.core.shortcut_filter import RouterAction, RouterActionType, ViewportShortcutFilter
from sketchprint.objects.context_manager import ContextStack
from sketchprint.objects.tag_manager import TagManager
from sketchprint.tools.base_tool import ToolManager
from sketchprint.tools.boolean_tools import BooleanTool
from sketchprint.tools.curve_tools import ArcTool, CircleTool, PolygonTool
from sketchprint.tools.eraser_tool import EraserTool
from sketchprint.tools.fillet_tool import ChamferTool, FilletTool
from sketchprint.tools.follow_me_tool import FollowMeTool
from sketchprint.tools.line_tool import LineTool
from sketchprint.tools.measure_tools import Dimension3DTool, ProtractorTool, TapeMeasureTool
from sketchprint.tools.offset_tool import OffsetTool
from sketchprint.tools.paint_tool import PaintBucketTool
from sketchprint.tools.push_pull_tool import PushPullTool
from sketchprint.tools.rect_tools import RectangleTool, RotatedRectangleTool
from sketchprint.tools.select_tool import SelectTool
from sketchprint.tools.transform_tools import MoveTool, RotateTool, ScaleTool
from sketchprint.ui.entity_info_panel import EntityInfoPanel
from sketchprint.ui.materials_panel import MaterialsPanel
from sketchprint.ui.tags_panel import TagsPanel
from sketchprint.ui.vcb_widget import VCBWidget
from sketchprint.viewport.cursors import CursorBadge, CursorManager
from sketchprint.viewport.navigation_preset import SketchUpNavigationController


class WorkbenchController:
    """Coordinates ToolManager, VCBWidget, and ViewportShortcutFilter for the workbench."""

    def __init__(self) -> None:
        self.vcb_widget: Optional[VCBWidget] = None
        self.tool_manager: Optional[ToolManager] = None
        self.shortcut_filter: Optional[ViewportShortcutFilter] = None
        self.context_stack: ContextStack = ContextStack()
        self.tag_manager: TagManager = TagManager()
        self.entity_info_panel: Optional[EntityInfoPanel] = None
        self.tags_panel: Optional[TagsPanel] = None
        self.materials_panel: Optional[MaterialsPanel] = None
        self.navigation_controller: SketchUpNavigationController = SketchUpNavigationController(
            preset=get_preferences().get_string("navigation_preset", "freecad")
        )
        self.cursor_manager: CursorManager = CursorManager()
        self._active: bool = False

    def _ensure_initialized(self) -> None:
        if self.tool_manager is not None:
            return
        self.vcb_widget = VCBWidget(on_commit=self._handle_vcb_widget_commit)
        self.tool_manager = ToolManager(vcb_widget=self.vcb_widget, status_cb=self._show_status)
        self.tool_manager.register_tool("select", lambda: SelectTool(status_cb=self._show_status))
        self.tool_manager.register_tool("line", lambda: LineTool(status_cb=self._show_status))
        self.tool_manager.register_tool("rectangle", lambda: RectangleTool(status_cb=self._show_status))
        self.tool_manager.register_tool(
            "rotated_rectangle", lambda: RotatedRectangleTool(status_cb=self._show_status)
        )
        self.tool_manager.register_tool("circle", lambda: CircleTool(status_cb=self._show_status))
        self.tool_manager.register_tool("arc", lambda: ArcTool(mode="2pt", status_cb=self._show_status))
        self.tool_manager.register_tool("arc_3pt", lambda: ArcTool(mode="3pt", status_cb=self._show_status))
        self.tool_manager.register_tool("polygon", lambda: PolygonTool(status_cb=self._show_status))
        self.tool_manager.register_tool("offset", lambda: OffsetTool(status_cb=self._show_status))
        self.tool_manager.register_tool("push_pull", lambda: PushPullTool(status_cb=self._show_status))
        self.tool_manager.register_tool("eraser", lambda: EraserTool(status_cb=self._show_status))
        self.tool_manager.register_tool("move", lambda: MoveTool(status_cb=self._show_status))
        self.tool_manager.register_tool("rotate", lambda: RotateTool(status_cb=self._show_status))
        self.tool_manager.register_tool("scale", lambda: ScaleTool(status_cb=self._show_status))
        self.tool_manager.register_tool("follow_me", lambda: FollowMeTool(status_cb=self._show_status))
        self.tool_manager.register_tool("fillet", lambda: FilletTool(status_cb=self._show_status))
        self.tool_manager.register_tool("chamfer", lambda: ChamferTool(status_cb=self._show_status))
        self.tool_manager.register_tool(
            "boolean_union", lambda: BooleanTool(default_op="union", status_cb=self._show_status)
        )
        self.tool_manager.register_tool(
            "boolean_subtract", lambda: BooleanTool(default_op="subtract", status_cb=self._show_status)
        )
        self.tool_manager.register_tool(
            "boolean_intersect", lambda: BooleanTool(default_op="intersect", status_cb=self._show_status)
        )
        self.tool_manager.register_tool(
            "boolean_trim", lambda: BooleanTool(default_op="trim", status_cb=self._show_status)
        )
        self.tool_manager.register_tool("tape", lambda: TapeMeasureTool(status_cb=self._show_status))
        self.tool_manager.register_tool("protractor", lambda: ProtractorTool(status_cb=self._show_status))
        self.tool_manager.register_tool("dimension", lambda: Dimension3DTool(status_cb=self._show_status))
        self.tool_manager.register_tool("paint", lambda: PaintBucketTool(status_cb=self._show_status))
        self.shortcut_filter = ViewportShortcutFilter(
            on_action=self._handle_shortcut_action,
            has_vcb_buffer=self.tool_manager.has_vcb_buffer,
            is_tool_active=lambda: self.tool_manager.active_tool is not None,
            does_tool_accept_vcb=lambda: bool(
                self.tool_manager.active_tool and self.tool_manager.active_tool.accepts_vcb
            ),
        )

    def _handle_vcb_widget_commit(self, text: str) -> None:
        if self.tool_manager is None:
            return
        action = RouterAction(RouterActionType.VCB_COMMIT, payload=text)
        self.tool_manager.handle_router_action(action, doc=self._active_doc(), scene_graph=self._active_scene_graph())

    def _handle_shortcut_action(self, action: RouterAction) -> bool:
        if self.tool_manager is None:
            return False
        handled = self.tool_manager.handle_router_action(
            action,
            doc=self._active_doc(),
            scene_graph=self._active_scene_graph(),
        )
        if handled and action.action_type == RouterActionType.ACTIVATE_TOOL and self.tool_manager.active_tool_id:
            self.cursor_manager.apply_to_viewport(
                self._viewport_widget(),
                self.tool_manager.active_tool_id,
                badge=CursorBadge.NONE,
            )
        return handled

    @staticmethod
    def _active_doc() -> Any:
        try:
            import FreeCAD  # type: ignore

            return getattr(FreeCAD, "ActiveDocument", None)
        except Exception:
            return None

    @staticmethod
    def _active_scene_graph() -> Any:
        try:
            import FreeCAD  # type: ignore

            if not getattr(FreeCAD, "GuiUp", False):
                return None
            import FreeCADGui  # type: ignore

            gdoc = getattr(FreeCADGui, "ActiveDocument", None)
            view = getattr(gdoc, "ActiveView", None) if gdoc is not None else None
            if view is not None and hasattr(view, "getSceneGraph"):
                return view.getSceneGraph()
        except Exception:
            pass
        return None

    @staticmethod
    def _main_window() -> Any:
        try:
            import FreeCAD  # type: ignore

            if not getattr(FreeCAD, "GuiUp", False):
                return None
            import FreeCADGui  # type: ignore

            return FreeCADGui.getMainWindow()
        except Exception:
            return None

    @staticmethod
    def _viewport_widget() -> Any:
        try:
            import FreeCAD  # type: ignore

            if not getattr(FreeCAD, "GuiUp", False):
                return None
            import FreeCADGui  # type: ignore

            mw = FreeCADGui.getMainWindow()
            if mw is None:
                return None
            mdi = mw.centralWidget()
            if mdi is not None and hasattr(mdi, "activeSubWindow"):
                sub = mdi.activeSubWindow()
                if sub is not None:
                    return sub.widget()
        except Exception:
            pass
        return None

    def _show_status(self, message: str) -> None:
        try:
            mw = self._main_window()
            if mw is not None and hasattr(mw, "statusBar"):
                mw.statusBar().showMessage(message, 4000)
        except Exception:
            pass

    def on_workbench_activated(self) -> None:
        self._ensure_initialized()
        self._active = True
        mw = self._main_window()
        if self.vcb_widget is not None and mw is not None:
            self.vcb_widget.attach_to_status_bar(mw)
        self._attach_docks(mw)
        vp = self._viewport_widget()
        if self.shortcut_filter is not None and vp is not None:
            self.shortcut_filter.install_on_viewport(vp)
        self.navigation_controller.set_preset(
            get_preferences().get_string("navigation_preset", "freecad")
        )
        if vp is not None:
            self.navigation_controller.install_on_viewport(vp)

    def on_workbench_deactivated(self) -> None:
        self._active = False
        self.cursor_manager.restore_viewport(self._viewport_widget())
        self.navigation_controller.remove_from_viewport()
        if self.shortcut_filter is not None:
            self.shortcut_filter.remove_from_viewport()
        if self.tool_manager is not None:
            self.tool_manager.deactivate_current()
        mw = self._main_window()
        self._detach_docks(mw)
        if self.vcb_widget is not None and mw is not None:
            self.vcb_widget.detach_from_status_bar(mw)

    def _attach_docks(self, mw: Any) -> None:
        if mw is None:
            return
        try:
            from PySide6 import QtCore  # type: ignore

            if self.entity_info_panel is None:
                self.entity_info_panel = EntityInfoPanel(parent=mw)
            if self.tags_panel is None:
                self.tags_panel = TagsPanel(tag_manager=self.tag_manager, parent=mw)
            if self.materials_panel is None:
                self.materials_panel = MaterialsPanel(
                    on_material_selected=self._on_material_picked,
                    parent=mw,
                )
            for panel in (self.entity_info_panel, self.tags_panel, self.materials_panel):
                if panel.dock is not None:
                    mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, panel.dock)
                    panel.dock.show()
            if self.tags_panel is not None:
                self.tags_panel.refresh(self._active_doc())
        except Exception:
            pass

    def _detach_docks(self, mw: Any) -> None:
        for panel in (self.entity_info_panel, self.tags_panel, self.materials_panel):
            if panel is not None and panel.dock is not None:
                try:
                    panel.dock.hide()
                except Exception:
                    pass

    def _on_material_picked(self, material_key: str) -> None:
        if self.tool_manager is not None and isinstance(self.tool_manager.active_tool, PaintBucketTool):
            self.tool_manager.active_tool.set_material(material_key)

    def set_navigation_preset(self, preset_name: str) -> str:
        """Update and apply the active camera navigation preset ('freecad' or 'sketchup')."""
        get_preferences().set_string("navigation_preset", str(preset_name or "freecad"))
        preset = self.navigation_controller.set_preset(preset_name)
        return preset.value

    def update_cursor_badge(self, badge: CursorBadge) -> bool:
        """Update modifier badge for the active tool cursor on the 3D viewport."""
        return self.cursor_manager.update_badge_on_viewport(self._viewport_widget(), badge)

    def activate_tool(self, tool_id: str) -> bool:
        self._ensure_initialized()
        if self.tool_manager is None:
            return False
        tool = self.tool_manager.activate_tool(
            tool_id,
            doc=self._active_doc(),
            scene_graph=self._active_scene_graph(),
        )
        if tool is not None:
            self.cursor_manager.apply_to_viewport(
                self._viewport_widget(),
                tool_id,
                badge=CursorBadge.NONE,
            )
        return tool is not None


_CONTROLLER_SINGLETON: Optional[WorkbenchController] = None


def get_workbench_controller() -> WorkbenchController:
    global _CONTROLLER_SINGLETON
    if _CONTROLLER_SINGLETON is None:
        _CONTROLLER_SINGLETON = WorkbenchController()
    return _CONTROLLER_SINGLETON
