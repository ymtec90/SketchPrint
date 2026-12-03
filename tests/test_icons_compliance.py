"""Automated compliance and unit tests for Milestone M7: SketchPrint Icon System v2.1 & Cursors."""

from __future__ import annotations

import ast
import importlib
import pathlib
import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from types import SimpleNamespace

from sketchprint import get_icon_path
from sketchprint.objects.component_proxy import (
    get_component_def_icon_path,
    get_component_instance_icon_path,
)
from sketchprint.objects.group_proxy import get_group_icon_path
from sketchprint.objects.guide_proxy import ViewProviderGuide
from sketchprint.objects.solid_proxy import ViewProviderSketchPrintSolid
from sketchprint.ui.entity_info_panel import EntityInfoPanel
from sketchprint.ui.materials_panel import MaterialsPanel
from sketchprint.ui.tags_panel import TagsPanel
from sketchprint.viewport.cursors import (
    LOGICAL_CURSOR_SIZE,
    TOOL_CURSOR_SPECS,
    CursorBadge,
    CursorManager,
)
from sketchprint.workbench_controller import WorkbenchController

ROOT = pathlib.Path(__file__).resolve().parent.parent
ICONS_DIR = ROOT / "Resources" / "icons"

EXPECTED_ICONS = {
    # Brand (1)
    "SketchPrint.svg",
    # Toolbar 1 — Selecao (6)
    "SP_Select.svg",
    "SP_MakeGroup.svg",
    "SP_MakeComponent.svg",
    "SP_MakeUnique.svg",
    "SP_Explode.svg",
    "SP_Eraser.svg",
    # Toolbar 2 — Desenho (9)
    "SP_Line.svg",
    "SP_Rectangle.svg",
    "SP_RotatedRectangle.svg",
    "SP_Circle.svg",
    "SP_Arc2Pt.svg",
    "SP_Arc3Pt.svg",
    "SP_Polygon.svg",
    "SP_Offset.svg",
    "SP_DrawOnSurface.svg",
    # Toolbar 3 — Edicao 3D (12)
    "SP_PushPull.svg",
    "SP_Move.svg",
    "SP_Rotate.svg",
    "SP_Scale.svg",
    "SP_FollowMe.svg",
    "SP_Fillet.svg",
    "SP_Chamfer.svg",
    "SP_ShellOffset.svg",
    "SP_BooleanUnion.svg",
    "SP_BooleanSubtract.svg",
    "SP_BooleanIntersect.svg",
    "SP_BooleanTrim.svg",
    # Toolbar 4 — Construcao (4)
    "SP_TapeMeasure.svg",
    "SP_Protractor.svg",
    "SP_Dimension3D.svg",
    "SP_PaintBucket.svg",
    # Toolbar 5 — Fabricacao (9)
    "SP_ExportSlicer.svg",
    "SP_ExportFile.svg",
    "SP_ValidateManifold.svg",
    "SP_CutListBOM.svg",
    "SP_Export2D.svg",
    "SP_Nesting2D.svg",
    "SP_QuickSketch.svg",
    "SP_ImprintQuickSketch.svg",
    "SP_Preferences.svg",
    # Tree View Proxies (6)
    "SP_Tree_Solid.svg",
    "SP_Tree_Group.svg",
    "SP_Tree_ComponentDef.svg",
    "SP_Tree_ComponentInstance.svg",
    "SP_Tree_Guide.svg",
    "SP_Tree_Dimension3D.svg",
    # Panels / Docks (3)
    "SP_Panel_EntityInfo.svg",
    "SP_Panel_Tags.svg",
    "SP_Panel_Materials.svg",
    # Legacy v1.0 compatibility aliases (3)
    "QuickDraw.svg",
    "PushPull.svg",
    "PrintExport.svg",
}


def _extract_init_gui_command_classes() -> dict[str, type]:
    """Parse freecad/sketchprint/init_gui.py without importing FreeCADGui."""
    init_gui_path = ROOT / "freecad" / "sketchprint" / "init_gui.py"
    tree = ast.parse(init_gui_path.read_text(encoding="utf-8"))

    imports: dict[str, str] = {}
    cmd_mapping: dict[str, str] = {}

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                asname = alias.asname or alias.name
                imports[asname] = f"{node.module}:{alias.name}"
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "commands_to_register":
                    if isinstance(node.value, ast.Dict):
                        for k_node, v_node in zip(node.value.keys, node.value.values):
                            if (
                                isinstance(k_node, ast.Constant)
                                and isinstance(k_node.value, str)
                                and isinstance(v_node, ast.Call)
                                and isinstance(v_node.func, ast.Name)
                            ):
                                cmd_mapping[k_node.value] = v_node.func.id

    resolved: dict[str, type] = {}
    for cmd_name, cls_name in cmd_mapping.items():
        mod_path, attr = imports[cls_name].split(":")
        mod = importlib.import_module(mod_path)
        resolved[cmd_name] = getattr(mod, attr)
    return resolved


class TestIconsComplianceM7(unittest.TestCase):
    def test_expected_svg_inventory_complete(self) -> None:
        actual = {p.name for p in ICONS_DIR.glob("*.svg")}
        missing = sorted(EXPECTED_ICONS - actual)
        self.assertEqual(missing, [], f"Missing expected M7 SVG icons: {missing}")
        self.assertEqual(len(EXPECTED_ICONS), 53)

    def test_all_svgs_dual_theme_and_64x64_compliant(self) -> None:
        svg_files = sorted(ICONS_DIR.glob("*.svg"))
        self.assertGreaterEqual(len(svg_files), 53)

        for svg_path in svg_files:
            raw = svg_path.read_text(encoding="utf-8")
            self.assertLessEqual(
                svg_path.stat().st_size,
                12288,
                f"{svg_path.name} exceeds 12 KB budget",
            )
            lower = raw.lower()
            self.assertNotIn("<script", lower, f"{svg_path.name} contains <script>")
            self.assertNotIn("data:image", lower, f"{svg_path.name} contains embedded bitmap")
            cleaned = lower.replace("http://www.w3.org/2000/svg", "")
            self.assertNotIn("http://", cleaned, f"{svg_path.name} contains external http reference")
            self.assertNotIn("https://", cleaned, f"{svg_path.name} contains external https reference")

            root = ET.fromstring(raw)
            self.assertTrue(root.tag.endswith("svg"), f"{svg_path.name} root tag is {root.tag}")
            self.assertEqual(
                root.attrib.get("viewBox"),
                "0 0 64 64",
                f"{svg_path.name} must use viewBox='0 0 64 64'",
            )
            self.assertEqual(root.attrib.get("width"), "64", f"{svg_path.name} width != 64")
            self.assertEqual(root.attrib.get("height"), "64", f"{svg_path.name} height != 64")

            # Dual-Theme rule: structural dark outline required; no opaque white external strokes
            self.assertIn("#0F172A", raw.upper(), f"{svg_path.name} missing #0F172A outline")
            for elem in root.iter():
                stroke = (elem.attrib.get("stroke") or "").strip().upper()
                if stroke in ("#FFFFFF", "#FFF", "WHITE"):
                    op = float(elem.attrib.get("stroke-opacity", elem.attrib.get("opacity", "1.0")))
                    self.assertLess(
                        op,
                        0.6,
                        f"{svg_path.name} has opaque white stroke (breaks light theme)",
                    )

    def test_command_icons_unique_1_to_1_mapping(self) -> None:
        cmd_classes = _extract_init_gui_command_classes()
        self.assertGreaterEqual(len(cmd_classes), 36)

        seen_icons: dict[str, str] = {}
        for cmd_name, cls in cmd_classes.items():
            res = cls().GetResources()
            pixmap = res.get("Pixmap", "")
            self.assertTrue(pixmap, f"{cmd_name} returned empty Pixmap")
            p = pathlib.Path(pixmap)
            self.assertTrue(p.is_file(), f"{cmd_name} icon missing: {pixmap}")
            self.assertEqual(p.parent.resolve(), ICONS_DIR.resolve())
            self.assertNotEqual(
                p.name,
                "SketchPrint.svg",
                f"{cmd_name} must not share generic SketchPrint.svg",
            )
            self.assertTrue(
                p.name.startswith("SP_"),
                f"{cmd_name} must map to a dedicated SP_*.svg icon, got {p.name}",
            )

            # Alias SketchPrint_PrintExport shares ExportToSlicerCommand by design
            if cmd_name == "SketchPrint_PrintExport":
                continue
            self.assertNotIn(
                p.name,
                seen_icons,
                f"{cmd_name} duplicates icon {p.name} already used by {seen_icons.get(p.name)}",
            )
            seen_icons[p.name] = cmd_name

    def test_tree_view_proxies_and_panels_have_dedicated_icons(self) -> None:
        solid_vp = ViewProviderSketchPrintSolid(SimpleNamespace())
        self.assertEqual(pathlib.Path(solid_vp.getIcon()).name, "SP_Tree_Solid.svg")

        guide_vp = ViewProviderGuide(SimpleNamespace(Object=SimpleNamespace(SketchPrintType="GuideLine")))
        self.assertEqual(pathlib.Path(guide_vp.getIcon()).name, "SP_Tree_Guide.svg")

        dim_vp = ViewProviderGuide(SimpleNamespace(Object=SimpleNamespace(SketchPrintType="Dimension3D")))
        self.assertEqual(pathlib.Path(dim_vp.getIcon()).name, "SP_Tree_Dimension3D.svg")

        self.assertEqual(pathlib.Path(get_group_icon_path()).name, "SP_Tree_Group.svg")
        self.assertEqual(pathlib.Path(get_component_def_icon_path()).name, "SP_Tree_ComponentDef.svg")
        self.assertEqual(
            pathlib.Path(get_component_instance_icon_path()).name,
            "SP_Tree_ComponentInstance.svg",
        )

        self.assertTrue(pathlib.Path(get_icon_path(EntityInfoPanel.icon_name)).is_file())
        self.assertTrue(pathlib.Path(get_icon_path(TagsPanel.icon_name)).is_file())
        self.assertTrue(pathlib.Path(get_icon_path(MaterialsPanel.icon_name)).is_file())

    def test_cursors_headless_isolation_coverage_and_lifecycle(self) -> None:
        # 1. Headless isolation (RNF-010)
        code = (
            "import sys; "
            f"sys.path.insert(0, {str(ROOT)!r}); "
            "import sketchprint.viewport.cursors; "
            "forbidden = [m for m in ('FreeCADGui', 'PySide6', 'pivy') if m in sys.modules]; "
            "assert not forbidden, f'Forbidden GUI imports: {forbidden}'"
        )
        proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)

        # 2. Coverage across all registered WorkbenchController tools
        ctrl = WorkbenchController()
        ctrl._ensure_initialized()
        registered = set(ctrl.tool_manager._factories.keys())
        self.assertTrue(registered)
        for tool_id in registered:
            self.assertIn(tool_id, TOOL_CURSOR_SPECS, f"Missing cursor spec for {tool_id}")

        for tool_id, spec in TOOL_CURSOR_SPECS.items():
            self.assertTrue(
                pathlib.Path(get_icon_path(spec.icon_name)).is_file(),
                f"Missing icon for cursor {tool_id}: {spec.icon_name}",
            )
            hx, hy = spec.hotspot
            self.assertTrue(0 <= hx < LOGICAL_CURSOR_SIZE)
            self.assertTrue(0 <= hy < LOGICAL_CURSOR_SIZE)

        # 3. Lifecycle state + restore_viewport on mock widget
        class _MockViewport:
            def __init__(self) -> None:
                self.unset_called = 0

            def unsetCursor(self) -> None:
                self.unset_called += 1

        vp = _MockViewport()
        cm = CursorManager()
        cm.apply_to_viewport(vp, "push_pull")
        self.assertEqual(cm.active_tool_id, "push_pull")
        cm.update_badge_on_viewport(vp, CursorBadge.COPY)
        self.assertEqual(cm.active_badge, CursorBadge.COPY)
        cm.restore_viewport(vp)
        self.assertIsNone(cm.active_tool_id)
        self.assertEqual(cm.active_badge, CursorBadge.NONE)
        self.assertEqual(vp.unset_called, 1)


if __name__ == "__main__":
    unittest.main()
