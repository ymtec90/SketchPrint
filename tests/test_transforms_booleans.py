"""Headless tests for M4: Rotate (RF-011), Scale (RF-012), Follow Me (RF-013), Fillet (RF-015), Booleans (RF-016)."""

from __future__ import annotations

import math
import pathlib
import subprocess
import sys
import unittest

REPO_ROOT = str(pathlib.Path(__file__).resolve().parent.parent)


def _require_freecad() -> tuple:
    try:
        import FreeCAD  # type: ignore
        import Part  # type: ignore

        return FreeCAD, Part
    except ImportError:
        return None, None


class TestTransformsAndBooleans(unittest.TestCase):
    def setUp(self) -> None:
        self.FreeCAD, self.Part = _require_freecad()
        self._docs = []

    def tearDown(self) -> None:
        if self.FreeCAD is not None:
            for doc in self._docs:
                try:
                    self.FreeCAD.closeDocument(doc.Name)
                except Exception:
                    pass

    def _new_doc(self, name: str = "TestM4Doc"):
        doc = self.FreeCAD.newDocument(name)
        doc.UndoMode = 1
        self._docs.append(doc)
        return doc

    def _skip_if_no_freecad(self) -> None:
        if self.FreeCAD is None or self.Part is None:
            self.skipTest("FreeCAD/Part not available in pure Python runner")

    def test_m4_headless_module_isolation(self) -> None:
        """Ensure M4 geometry modules never import FreeCADGui/PySide6/pivy."""
        code = (
            "import sys; "
            f"sys.path.insert(0, {REPO_ROOT!r}); "
            "import sketchprint.geometry.direct_transforms; "
            "import sketchprint.geometry.sweep_fillet; "
            "import sketchprint.geometry.booleans; "
            "import sketchprint.geometry.manifold_check; "
            "forbidden = [m for m in ('FreeCADGui', 'PySide6', 'pivy') if m in sys.modules]; "
            "assert not forbidden, f'Forbidden GUI imports: {forbidden}'"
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

    def test_rotate_arbitrary_axis_and_radial_arrays(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.direct_transforms import rotate_copy_shape
        from sketchprint.objects.solid_proxy import create_sketchprint_solid
        from sketchprint.tools.transform_tools import RotateTool

        # 1. Arbitrary 3D tilted hinge axis (1, 1, 0)
        box = self.Part.makeBox(20.0, 10.0, 10.0)
        res_tilt = rotate_copy_shape(box, pivot=(0.0, 0.0, 0.0), axis=(1.0, 1.0, 0.0), angle_deg=90.0)
        self.assertTrue(res_tilt.shape.isValid())
        self.assertTrue(res_tilt.shape.isClosed())
        self.assertAlmostEqual(res_tilt.shape.Volume, box.Volume, places=2)

        # 2. RotateTool Ctrl copy 30 deg -> PostAdjust *11 -> 12 pieces; PostAdjust /4 -> 5 pieces
        doc = self._new_doc("TestRotateDoc")
        spoke = self.Part.makeBox(10.0, 4.0, 4.0)
        spoke.translate(self.FreeCAD.Vector(20.0, -2.0, 0.0))
        solid = create_sketchprint_solid(doc, "Spoke", shape=spoke)
        doc.recompute()

        rot = RotateTool()
        rot.activate(doc=doc)
        rot.toggle_copy_mode()
        rot.execute_rotate_or_copy(solid, pivot=(0.0, 0.0, 0.0), axis=(0.0, 0.0, 1.0), angle_deg=30.0)
        self.assertEqual(len(solid.Shape.Solids), 2)
        self.assertEqual(doc.UndoCount, 1)

        rot.on_vcb_commit("*11")
        self.assertEqual(len(solid.Shape.Solids), 12)
        self.assertEqual(doc.UndoCount, 1)

        rot.on_vcb_commit("120°")
        rot.on_vcb_commit("/4")
        self.assertEqual(len(solid.Shape.Solids), 5)
        self.assertEqual(doc.UndoCount, 1)
        rot.deactivate()

    def test_scale_26_handles_mirror_absolute_and_app_link(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.direct_transforms import generate_scale_handles, scale_shape
        from sketchprint.objects.solid_proxy import create_sketchprint_solid
        from sketchprint.tools.transform_tools import ScaleTool

        # Asymmetric L-shaped solid
        b1 = self.Part.makeBox(100.0, 20.0, 20.0)
        b2 = self.Part.makeBox(20.0, 60.0, 20.0)
        l_solid = b1.fuse(b2).removeSplitter()

        # 26 handles: 8 corners, 12 edges, 6 faces
        handles = generate_scale_handles(l_solid)
        self.assertEqual(len(handles), 26)
        self.assertEqual(sum(1 for h in handles if h.kind == "corner"), 8)
        self.assertEqual(sum(1 for h in handles if h.kind == "edge"), 12)
        self.assertEqual(sum(1 for h in handles if h.kind == "face"), 6)

        # Mirror -1 along X face handle (+1, 0, 0) -> opposite pivot at X=0 -> X in [-100, 0]
        res_mir = scale_shape(l_solid, factors=-1.0, handle_coords=(1, 0, 0))
        self.assertTrue(res_mir.mirrored)
        self.assertTrue(res_mir.shape.isValid())
        self.assertTrue(res_mir.shape.isClosed())
        self.assertAlmostEqual(res_mir.shape.Volume, l_solid.Volume, places=2)
        self.assertAlmostEqual(res_mir.shape.BoundBox.XMin, -100.0, places=3)
        self.assertAlmostEqual(res_mir.shape.BoundBox.XMax, 0.0, places=3)

        # Non-uniform scale 1.5;1;2 -> Volume * 3.0
        res_nu = scale_shape(l_solid, factors=(1.5, 1.0, 2.0))
        self.assertTrue(res_nu.shape.isValid())
        self.assertTrue(res_nu.shape.isClosed())
        self.assertAlmostEqual(res_nu.shape.Volume, l_solid.Volume * 3.0, places=1)

        # ScaleTool VCB PostAdjust: 250mm absolute on X face handle, Ctrl center-symmetric
        doc = self._new_doc("TestScaleDoc")
        box = self.Part.makeBox(100.0, 40.0, 20.0)
        solid = create_sketchprint_solid(doc, "ScaleBox", shape=box)
        doc.recompute()

        scale = ScaleTool()
        scale.activate(doc=doc)
        scale.execute_scale(solid, factors=1.5, handle_coords=(1, 0, 0))
        self.assertAlmostEqual(solid.Shape.BoundBox.XLength, 150.0, places=3)
        self.assertEqual(doc.UndoCount, 1)

        scale.on_vcb_commit("250mm")
        self.assertAlmostEqual(solid.Shape.BoundBox.XLength, 250.0, places=3)
        self.assertAlmostEqual(solid.Shape.BoundBox.YLength, 40.0, places=3)
        self.assertEqual(doc.UndoCount, 1)

        # Symmetric scale from center preserves center (50, 20, 10)
        res_sym = scale_shape(box, factors=2.0, from_center=True)
        self.assertAlmostEqual(res_sym.shape.BoundBox.Center.x, 50.0, places=3)
        self.assertAlmostEqual(res_sym.shape.BoundBox.Center.y, 20.0, places=3)
        self.assertAlmostEqual(res_sym.shape.BoundBox.Center.z, 10.0, places=3)

        # App::Link component instance scaling leaves master solid unchanged
        master = create_sketchprint_solid(doc, "MasterDef", shape=self.Part.makeBox(10.0, 10.0, 10.0))
        link = doc.addObject("App::Link", "CompInstance")
        link.LinkedObject = master
        doc.recompute()
        scale.execute_scale(link, factors=(2.0, 3.0, 1.0))
        self.assertAlmostEqual(master.Shape.Volume, 1000.0, places=3)
        if hasattr(link, "ScaleVector"):
            self.assertAlmostEqual(link.ScaleVector.x, 2.0, places=3)
            self.assertAlmostEqual(link.ScaleVector.y, 3.0, places=3)
        scale.deactivate()

    def test_follow_me_mitered_square_sphere_and_torus(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.primitives import (
            make_arc_2pt_edge,
            make_circle_edge,
            make_circle_face,
            make_line_edge,
        )
        from sketchprint.geometry.sweep_fillet import execute_follow_me
        from sketchprint.objects.solid_proxy import create_sketchprint_solid
        from sketchprint.tools.follow_me_tool import FollowMeTool

        # 1. Rectangular skirting (x in [0..10], y=0, z in [0..20]) swept around 100x100 square
        prof_pts = [
            self.FreeCAD.Vector(0, 0, 0),
            self.FreeCAD.Vector(10, 0, 0),
            self.FreeCAD.Vector(10, 0, 20),
            self.FreeCAD.Vector(0, 0, 20),
            self.FreeCAD.Vector(0, 0, 0),
        ]
        profile_face = self.Part.Face(self.Part.makePolygon(prof_pts))
        path_pts = [
            self.FreeCAD.Vector(0, 0, 0),
            self.FreeCAD.Vector(0, 100, 0),
            self.FreeCAD.Vector(100, 100, 0),
            self.FreeCAD.Vector(100, 0, 0),
            self.FreeCAD.Vector(0, 0, 0),
        ]
        path_wire = self.Part.makePolygon(path_pts)
        res_skirting = execute_follow_me(profile_face, path_wire)
        self.assertTrue(res_skirting.path_closed)
        self.assertFalse(res_skirting.used_revolve)
        self.assertTrue(res_skirting.shape.isValid())
        self.assertTrue(res_skirting.shape.isClosed())
        # Outer 100x100x20 minus inner 80x80x20 (or 120x120 - 100x100 depending on normal) -> exact mitered loop
        self.assertGreater(res_skirting.shape.Volume, 10000.0)

        # 2. Semicircle profile R=15 swept around circular path -> closed sphere
        semi_arc = make_arc_2pt_edge((0, 0, -15), (0, 0, 15), bulge=15.0, normal=(0, -1, 0))
        semi_chord = make_line_edge((0, 0, 15), (0, 0, -15))
        semi_face = self.Part.Face(self.Part.Wire([semi_arc, semi_chord]))
        circ_path = make_circle_edge((0, 0, 0), (0, 0, 1), 15.0)
        res_sphere = execute_follow_me(semi_face, [circ_path])
        self.assertTrue(res_sphere.used_revolve)
        self.assertTrue(res_sphere.shape.isValid())
        self.assertTrue(res_sphere.shape.isClosed())
        self.assertAlmostEqual(res_sphere.shape.Volume, (4.0 / 3.0) * math.pi * (15.0 ** 3), places=0)

        # 3. Circular profile r=5 at x=20 swept around Z circle R=20 -> closed torus
        torus_prof = make_circle_face((20, 0, 0), (0, 1, 0), 5.0)
        doc = self._new_doc("TestFollowMeDoc")
        solid = create_sketchprint_solid(doc, "Torus")
        fm = FollowMeTool()
        fm.activate(doc=doc)
        res_torus = fm.execute_follow_me_on_solid(solid, torus_prof, [circ_path])
        self.assertTrue(res_torus.shape.isValid())
        self.assertTrue(res_torus.shape.isClosed())
        expected_torus_vol = 2.0 * (math.pi ** 2) * 20.0 * (5.0 ** 2)
        self.assertAlmostEqual(solid.Shape.Volume, expected_torus_vol, places=0)
        fm.deactivate()

    def test_fillet_chamfer_and_geometric_limit_guard(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.face_utils import GeometryError
        from sketchprint.geometry.sweep_fillet import execute_chamfer, execute_fillet
        from sketchprint.objects.solid_proxy import create_sketchprint_solid
        from sketchprint.tools.fillet_tool import FilletTool

        doc = self._new_doc("TestFilletDoc")
        self.assertEqual(doc.UndoCount, 0, f"Initial UndoNames={doc.UndoNames}")
        box = self.Part.makeBox(40.0, 40.0, 20.0)
        solid = create_sketchprint_solid(doc, "FilletBox", shape=box)
        doc.recompute()

        # 4 vertical edges (length 20, x in {0,40}, y in {0,40})
        vert_edges = [
            i
            for i, e in enumerate(solid.Shape.Edges)
            if abs(e.CenterOfMass.z - 10.0) < 1e-4 and abs(e.Length - 20.0) < 1e-4
        ]
        self.assertEqual(len(vert_edges), 4)

        fillet = FilletTool()
        fillet.activate(doc=doc)
        fillet.start_fillet(solid, vert_edges, 5.0)
        self.assertTrue(solid.Shape.isValid())
        self.assertTrue(solid.Shape.isClosed())
        self.assertTrue(any(f.Surface.TypeId == "Part::GeomCylinder" for f in solid.Shape.Faces))
        expected_v5 = 40.0 * 40.0 * 20.0 - (4.0 - math.pi) * (5.0 ** 2) * 20.0
        self.assertAlmostEqual(solid.Shape.Volume, expected_v5, places=1)
        self.assertEqual(doc.UndoCount, 1, f"UndoNames={doc.UndoNames}")

        # PostAdjust radius to 8mm in same Undo step
        fillet.on_vcb_commit("8")
        expected_v8 = 40.0 * 40.0 * 20.0 - (4.0 - math.pi) * (8.0 ** 2) * 20.0
        self.assertAlmostEqual(solid.Shape.Volume, expected_v8, places=1)
        self.assertEqual(doc.UndoCount, 1, f"UndoNames={doc.UndoNames}")
        fillet.deactivate()

        # Chamfer 3mm on 4 vertical edges of fresh 40x40x20 box
        res_chamfer = execute_chamfer(box, vert_edges, 3.0)
        self.assertTrue(res_chamfer.shape.isValid())
        self.assertTrue(res_chamfer.shape.isClosed())
        expected_chamfer = 40.0 * 40.0 * 20.0 - 4.0 * (0.5 * 3.0 * 3.0) * 20.0
        self.assertAlmostEqual(res_chamfer.shape.Volume, expected_chamfer, places=1)

        # Excessive radius 30mm on 40mm box raises GeometryError non-destructively
        with self.assertRaises(GeometryError):
            execute_fillet(box, vert_edges, 30.0)

    def test_booleans_and_manifold_open_edge_blocking(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.booleans import execute_boolean
        from sketchprint.geometry.manifold_check import NonManifoldError, check_solid_manifold
        from sketchprint.objects.solid_proxy import create_sketchprint_solid
        from sketchprint.tools.boolean_tools import BooleanTool

        box_a = self.Part.makeBox(20.0, 20.0, 20.0)  # Vol 8000
        box_b = self.Part.makeBox(20.0, 20.0, 20.0)
        box_b.translate(self.FreeCAD.Vector(10.0, 0.0, 0.0))  # Overlap 10x20x20 = 4000

        # Valid Union, Subtract, Intersect
        res_u = execute_boolean(box_a, box_b, "union")
        self.assertTrue(res_u.shape.isValid() and res_u.shape.isClosed())
        self.assertAlmostEqual(res_u.shape.Volume, 12000.0, places=2)

        res_s = execute_boolean(box_a, box_b, "subtract")
        self.assertTrue(res_s.shape.isValid() and res_s.shape.isClosed())
        self.assertAlmostEqual(res_s.shape.Volume, 4000.0, places=2)

        res_i = execute_boolean(box_a, box_b, "intersect")
        self.assertTrue(res_i.shape.isValid() and res_i.shape.isClosed())
        self.assertAlmostEqual(res_i.shape.Volume, 4000.0, places=2)

        # Trim keeps tool in document while subtracting from target
        doc = self._new_doc("TestBoolDoc")
        obj_a = create_sketchprint_solid(doc, "TargetA", shape=box_a)
        obj_b = create_sketchprint_solid(doc, "ToolB", shape=box_b)
        doc.recompute()

        btool = BooleanTool(default_op="trim")
        btool.activate(doc=doc)
        btool.execute_boolean_op(obj_a, obj_b, operation="trim", keep_tool=True)
        self.assertAlmostEqual(obj_a.Shape.Volume, 4000.0, places=2)
        self.assertIsNotNone(doc.getObject("ToolB"))

        # Open box (remove 1 face -> 4 naked edges) blocked by Manifold validator
        open_shell = self.Part.Shell(box_a.Faces[:5])
        rep = check_solid_manifold(open_shell)
        self.assertFalse(rep.is_manifold)
        self.assertEqual(len(rep.open_edges), 4)

        obj_open = create_sketchprint_solid(doc, "OpenShell", shape=open_shell)
        with self.assertRaises(NonManifoldError) as ctx:
            btool.execute_boolean_op(obj_open, obj_b, operation="union")
        self.assertEqual(len(ctx.exception.report.open_edges), 4)
        btool.deactivate()

    def test_coin3d_m4_gizmos_hygiene_when_pivy_available(self) -> None:
        try:
            from pivy import coin  # type: ignore
        except ImportError:
            self.skipTest("pivy.coin not available")

        if hasattr(coin.SoDB, "isInitialized") and not coin.SoDB.isInitialized():
            coin.SoDB.init()

        from types import SimpleNamespace
        from sketchprint.viewport.overlay_manager import OverlayManager
        from sketchprint.viewport.preview_mesh import (
            build_protractor_gizmo,
            build_scale_box_gizmo,
        )

        scene = coin.SoSeparator()
        om = OverlayManager(scene_graph=scene)
        om.attach()
        self.assertEqual(scene.getNumChildren(), 1)

        prot = build_protractor_gizmo((0, 0, 0), (0, 0, 1), radius=25.0)
        dummy_handles = [
            SimpleNamespace(index=i, position=(float(i), 0.0, 0.0)) for i in range(26)
        ]
        sbox = build_scale_box_gizmo(dummy_handles, (0, 0, 0), (10, 10, 10), active_handle_idx=0)
        om.set_preview_nodes([prot, sbox])
        om.detach()
        self.assertEqual(scene.getNumChildren(), 0)


if __name__ == "__main__":
    unittest.main()
