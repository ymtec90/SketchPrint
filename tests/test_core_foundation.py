"""Tests for M1 architecture: headless isolation, transactions, shortcuts, InteractiveTool, and Coin3D."""

from __future__ import annotations

import pathlib
import subprocess
import sys
import unittest
from typing import Any, List

from sketchprint.core.preferences import SketchPrintPreferences
from sketchprint.core.shortcut_filter import (
    SHORTCUT_MAP,
    FocusContext,
    KeyEventInfo,
    RouterActionType,
    ShortcutRouter,
)
from sketchprint.core.transactions import PostAdjustSession, TransactionManager
from sketchprint.core.vcb_parser import VCBKind, parse_vcb
from sketchprint.inference.raycaster import CameraRay
from sketchprint.tools.base_tool import InteractiveTool, ToolManager, ToolState
from sketchprint.tools.select_tool import BoxSelectMode, SelectTool, classify_box_mode
from sketchprint.ui.vcb_widget import VCBWidget
from sketchprint.workbench_controller import WorkbenchController

REPO_ROOT = str(pathlib.Path(__file__).resolve().parent.parent)


class _DummyTool(InteractiveTool):
    tool_id = "dummy"
    transaction_name = "Dummy Op"
    vcb_label = "Comprimento:"
    vcb_mode = "length"

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.applied_values: List[float] = []

    def build_commit_params(self, snap: Any, modifiers: Any = None) -> float:
        return round(snap.point[0] - self.origin_point[0], 6)

    def build_commit_params_from_vcb(self, vcb_value: Any) -> float:
        return float(vcb_value.value)

    def build_post_adjust_params(self, vcb_value: Any, previous_params: Any) -> float:
        return float(vcb_value.value)

    def apply_operation(self, params: float) -> float:
        if params < 0:
            raise ValueError("Negative not allowed in dummy tool")
        self.applied_values.append(params)
        return params

    def rollback_operation(self) -> None:
        if self.applied_values:
            self.applied_values.pop()


class _FakeDoc:
    def __init__(self) -> None:
        self.events: List[str] = []
        self.state_stack: List[Any] = [0]
        self.value: Any = 0
        self.open_tx: str | None = None

    @property
    def UndoCount(self) -> int:
        return max(0, len(self.state_stack) - 1)

    def openTransaction(self, name: str) -> None:
        self.open_tx = name
        self.events.append(f"open:{name}")

    def commitTransaction(self) -> None:
        self.state_stack.append(self.value)
        self.events.append(f"commit:{self.open_tx}")
        self.open_tx = None

    def abortTransaction(self) -> None:
        self.value = self.state_stack[-1]
        self.events.append(f"abort:{self.open_tx}")
        self.open_tx = None

    def recompute(self) -> None:
        self.events.append("recompute")

    def undo(self) -> None:
        if len(self.state_stack) > 1:
            self.state_stack.pop()
            self.value = self.state_stack[-1]
            self.events.append("undo")


class TestCoreFoundation(unittest.TestCase):
    def test_headless_module_isolation_rnf010(self) -> None:
        """Ensure core, geometry, and inference modules never import FreeCADGui/PySide6/pivy."""
        code = (
            "import sys; "
            f"sys.path.insert(0, {REPO_ROOT!r}); "
            "import sketchprint.geometry.tolerances; "
            "import sketchprint.core.preferences; "
            "import sketchprint.core.units_helper; "
            "import sketchprint.core.vcb_parser; "
            "import sketchprint.core.transactions; "
            "import sketchprint.core.shortcut_filter; "
            "import sketchprint.inference.snap_types; "
            "import sketchprint.inference.raycaster; "
            "import sketchprint.inference.spatial_index; "
            "import sketchprint.inference.snap_engine; "
            "forbidden = [m for m in ('FreeCADGui', 'PySide6', 'pivy') if m in sys.modules]; "
            "assert not forbidden, f'Forbidden GUI imports found: {forbidden}'"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"Headless isolation failed:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}",
        )

    def test_preferences_defaults_and_roundtrip(self) -> None:
        prefs = SketchPrintPreferences()
        self.assertAlmostEqual(prefs.get_float("snap_radius_px"), 12.0)
        prefs.set_float("snap_radius_px", 18.0)
        self.assertAlmostEqual(prefs.get_float("snap_radius_px"), 18.0)
        prefs.reset_defaults()
        self.assertAlmostEqual(prefs.get_float("snap_radius_px"), 12.0)

    def test_transactions_and_post_adjust_atomic_undo(self) -> None:
        doc = _FakeDoc()
        tx = TransactionManager()

        def apply_fn(val: float) -> float:
            if val == -999:
                raise RuntimeError("Simulated OCCError")
            doc.value = val
            return val

        session = PostAdjustSession(doc=doc, name="Extrude", apply_fn=apply_fn, tx_manager=tx)
        session.commit_initial(10.0)
        self.assertEqual(doc.value, 10.0)
        self.assertEqual(doc.UndoCount, 1)
        self.assertFalse(tx.is_open)

        # PostAdjust updates value and keeps UndoCount == 1
        session.reapply(25.0)
        self.assertEqual(doc.value, 25.0)
        self.assertEqual(doc.UndoCount, 1)

        # Failed PostAdjust aborts and restores prior valid value (25.0)
        with self.assertRaises(RuntimeError):
            session.reapply(-999)
        self.assertFalse(tx.is_open)
        self.assertEqual(doc.value, 25.0)
        self.assertEqual(doc.UndoCount, 1)

    def test_freecad_document_post_adjust_when_available(self) -> None:
        try:
            import FreeCAD  # type: ignore
            import Part  # type: ignore
        except ImportError:
            self.skipTest("FreeCAD document engine not available in pure Python runner")

        doc = FreeCAD.newDocument("TestPostAdjustDoc")
        try:
            doc.UndoMode = 1
            feat = doc.addObject("Part::Feature", "Block")
            feat.Shape = Part.makeBox(10.0, 10.0, 10.0)
            doc.recompute()

            def apply_height(h: float) -> float:
                feat.Shape = Part.makeBox(10.0, 10.0, h)
                return h

            session = PostAdjustSession(doc=doc, name="SketchPrint BoxHeight", apply_fn=apply_height)
            session.commit_initial(25.0)
            self.assertAlmostEqual(feat.Shape.Volume, 2500.0, places=3)
            self.assertEqual(doc.UndoCount, 1)

            session.reapply(40.0)
            self.assertAlmostEqual(feat.Shape.Volume, 4000.0, places=3)
            self.assertEqual(doc.UndoCount, 1)

            doc.undo()
            self.assertAlmostEqual(feat.Shape.Volume, 1000.0, places=3)
        finally:
            FreeCAD.closeDocument(doc.Name)

    def test_shortcut_router_isolation_and_vcb_precedence(self) -> None:
        router = ShortcutRouter()
        vp = FocusContext(in_viewport=True)
        tree = FocusContext(in_viewport=False, in_tree_view=True)
        text_box = FocusContext(in_viewport=True, in_text_input=True)
        modal = FocusContext(in_viewport=True, modal_active=True)

        # TreeView Space MUST pass through to FreeCAD (never hijack visibility toggle)
        self.assertIsNone(
            router.route_key(KeyEventInfo(key="Space", text=" "), tree, False, True)
        )
        # Text input and modal MUST pass through
        self.assertIsNone(
            router.route_key(KeyEventInfo(key="L", text="l"), text_box, False, True)
        )
        self.assertIsNone(
            router.route_key(KeyEventInfo(key="L", text="l"), modal, False, True)
        )
        # Ctrl+Z / Cmd+S MUST pass through
        self.assertIsNone(
            router.route_key(KeyEventInfo(key="Z", text="z", ctrl=True), vp, False, True)
        )

        # All 14 1-key shortcuts work in viewport when VCB buffer is empty
        self.assertEqual(len(SHORTCUT_MAP), 14)
        for key_name, expected_tool in SHORTCUT_MAP.items():
            act = router.route_key(KeyEventInfo(key=key_name), vp, False, True)
            self.assertIsNotNone(act, f"Missing route for {key_name}")
            self.assertEqual(act.action_type, RouterActionType.ACTIVATE_TOOL)
            self.assertEqual(act.payload, expected_tool)

        # VCB precedence: typing "6s" or "2.5m" or "*4" must feed VCB, NOT trigger Scale/Move
        for starter in ("6", "2", "*"):
            act = router.route_key(KeyEventInfo(key=starter, text=starter), vp, False, True, True)
            self.assertEqual(act.action_type, RouterActionType.VCB_CHAR)
        for cont in ("s", "m", "x", "r"):
            act = router.route_key(KeyEventInfo(key=cont.upper(), text=cont), vp, True, True, True)
            self.assertEqual(act.action_type, RouterActionType.VCB_CHAR)

        # Esc clears buffer first, then escapes tool
        self.assertEqual(
            router.route_key(KeyEventInfo(key="Escape"), vp, True, True).action_type,
            RouterActionType.VCB_CLEAR,
        )
        self.assertEqual(
            router.route_key(KeyEventInfo(key="Escape"), vp, False, True).action_type,
            RouterActionType.TOOL_ESCAPE,
        )

    def test_interactive_tool_state_machine_and_tool_manager(self) -> None:
        tm = ToolManager()
        tm.register_tool("dummy", lambda: _DummyTool())
        tool = tm.activate_tool("dummy")
        self.assertIsNotNone(tool)
        self.assertEqual(tool.state, ToolState.PICK_ORIGIN)

        # Pick origin -> Dragging -> VCB commit -> PostAdjust
        tool.on_mouse_press("left", CameraRay(origin=(0.0, 0.0, 50.0), direction=(0.0, 0.0, -1.0)))
        self.assertEqual(tool.state, ToolState.DRAGGING_PREVIEW)

        tool.on_vcb_commit("20")
        self.assertEqual(tool.state, ToolState.COMMITTED_POST_ADJUST)
        self.assertEqual(tool.applied_values, [20.0])

        # Live PostAdjust via VCB
        tool.on_vcb_commit("35.5")
        self.assertEqual(tool.state, ToolState.COMMITTED_POST_ADJUST)
        self.assertEqual(tool.applied_values, [35.5])

        # Esc from PostAdjust returns cleanly to PICK_ORIGIN
        tool.on_escape()
        self.assertEqual(tool.state, ToolState.PICK_ORIGIN)
        tm.deactivate_current()
        self.assertEqual(tool.state, ToolState.IDLE)

    def test_vcb_widget_tool_manager_and_controller_integration(self) -> None:
        vcb = VCBWidget()
        tm = ToolManager(vcb_widget=vcb)
        tm.register_tool("dummy", lambda: _DummyTool())
        tool = tm.activate_tool("dummy")
        self.assertEqual(vcb.get_label(), "Comprimento:")

        tool.on_mouse_press("left", CameraRay(origin=(0.0, 0.0, 50.0), direction=(0.0, 0.0, -1.0)))
        tm.handle_router_action(
            ShortcutRouter().route_key(
                KeyEventInfo(key="2", text="2"),
                FocusContext(in_viewport=True),
                False,
                True,
                True,
            )
        )
        tm.handle_router_action(
            ShortcutRouter().route_key(
                KeyEventInfo(key="5", text="5"),
                FocusContext(in_viewport=True),
                True,
                True,
                True,
            )
        )
        self.assertEqual(vcb.get_buffer(), "25")
        tm.handle_router_action(
            ShortcutRouter().route_key(
                KeyEventInfo(key="Return"),
                FocusContext(in_viewport=True),
                True,
                True,
                True,
            )
        )
        self.assertEqual(tool.applied_values, [25.0])
        self.assertFalse(vcb.has_buffer())

        ctrl = WorkbenchController()
        ctrl.on_workbench_activated()
        self.assertTrue(ctrl.activate_tool("select"))
        ctrl.on_workbench_deactivated()

    def test_select_tool_box_modes(self) -> None:
        self.assertEqual(classify_box_mode(10.0, 100.0), BoxSelectMode.CONTAINMENT)
        self.assertEqual(classify_box_mode(100.0, 10.0), BoxSelectMode.CROSSING)

        sel = SelectTool()
        sel.activate()
        sel.start_box_drag((10.0, 10.0), (10.0, 10.0, 0.0))
        m1 = sel.update_box_drag((80.0, 50.0), [(10, 10, 0), (80, 10, 0), (80, 50, 0), (10, 50, 0)])
        self.assertEqual(m1, BoxSelectMode.CONTAINMENT)
        m2 = sel.update_box_drag((2.0, 50.0), [(10, 10, 0), (2, 10, 0), (2, 50, 0), (10, 50, 0)])
        self.assertEqual(m2, BoxSelectMode.CROSSING)
        sel.deactivate()

    def test_coin3d_overlay_hygiene_when_pivy_available(self) -> None:
        try:
            from pivy import coin  # type: ignore
        except ImportError:
            self.skipTest("pivy.coin not available")

        if hasattr(coin.SoDB, "isInitialized") and not coin.SoDB.isInitialized():
            coin.SoDB.init()

        from sketchprint.inference.snap_types import SnapResult, SnapType
        from sketchprint.viewport.overlay_manager import OverlayManager
        from sketchprint.viewport.preview_mesh import build_selection_box_preview

        scene = coin.SoSeparator()
        baseline_children = coin.SoSeparator()
        scene.addChild(baseline_children)
        self.assertEqual(scene.getNumChildren(), 1)

        # Normal attach/render/detach returns scenegraph to exact child count
        om = OverlayManager(scene_graph=scene)
        self.assertTrue(om.attach())
        self.assertEqual(scene.getNumChildren(), 2)
        # First child inside overlay root must be UNPICKABLE SoPickStyle
        pick_node = om.root_node.getChild(0)
        self.assertEqual(pick_node.style.getValue(), coin.SoPickStyle.UNPICKABLE)

        snap = SnapResult(
            snap_type=SnapType.ENDPOINT,
            point=(10.0, 20.0, 0.0),
            priority=1,
            screen_distance=1.0,
            world_distance=0.5,
            reference_point=(0.0, 0.0, 0.0),
            locked=True,
        )
        om.set_snap_result(snap, origin=(0.0, 0.0, 0.0))
        box = build_selection_box_preview([(0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 0)], crossing=True)
        om.set_preview_nodes([box])
        om.detach()
        self.assertFalse(om.is_attached)
        self.assertEqual(scene.getNumChildren(), 1)

        # Exception inside tool/context manager MUST still leave zero orphan nodes
        with self.assertRaises(RuntimeError):
            with OverlayManager(scene_graph=scene) as om2:
                self.assertEqual(scene.getNumChildren(), 2)
                om2.set_preview_nodes([box])
                raise RuntimeError("Simulated tool error")
        self.assertEqual(scene.getNumChildren(), 1)


if __name__ == "__main__":
    unittest.main()
