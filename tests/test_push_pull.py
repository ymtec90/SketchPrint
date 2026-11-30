"""Headless B-Rep tests for M3: Push/Pull (RF-009), Borracha (RF-014), and Mover/Copiar (RF-010)."""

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


class TestPushPullAndCoreEdit(unittest.TestCase):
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

    def _new_doc(self, name: str = "TestM3Doc"):
        doc = self.FreeCAD.newDocument(name)
        doc.UndoMode = 1
        self._docs.append(doc)
        return doc

    def _skip_if_no_freecad(self) -> None:
        if self.FreeCAD is None or self.Part is None:
            self.skipTest("FreeCAD/Part not available in pure Python runner")

    def test_m3_headless_module_isolation(self) -> None:
        """Ensure M3 geometry modules never import FreeCADGui/PySide6/pivy."""
        code = (
            "import sys; "
            f"sys.path.insert(0, {REPO_ROOT!r}); "
            "import sketchprint.geometry.push_pull_ops; "
            "import sketchprint.geometry.healing; "
            "import sketchprint.geometry.direct_transforms; "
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

    def test_push_pull_standalone_face_and_solid_addition_and_ctrl(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.primitives import make_rectangle_face
        from sketchprint.geometry.push_pull_ops import execute_push_pull

        # 1. Standalone 100x50 face extruded +20 -> Volume 100000, 6 faces
        face = make_rectangle_face((0, 0, 0), (100, 50, 0))
        res1 = execute_push_pull(face, 0, 20.0)
        self.assertTrue(res1.shape.isValid())
        self.assertTrue(res1.shape.isClosed())
        self.assertEqual(len(res1.shape.Faces), 6)
        self.assertAlmostEqual(res1.shape.Volume, 100000.0, places=2)

        # Find top face (normal +Z, z == 20)
        top_idx = max(range(len(res1.shape.Faces)), key=lambda i: res1.shape.Faces[i].CenterOfMass.z)

        # 2. Addition +10 without Ctrl -> walls merge cleanly (6 faces, Volume 150000)
        res_fuse = execute_push_pull(res1.shape, top_idx, 10.0, create_new_face=False)
        self.assertTrue(res_fuse.shape.isValid())
        self.assertTrue(res_fuse.shape.isClosed())
        self.assertEqual(len(res_fuse.shape.Faces), 6)
        self.assertAlmostEqual(res_fuse.shape.Volume, 150000.0, places=2)

        # 3. Addition +10 with Ctrl (create_new_face=True) -> perimeter seam preserved (10 faces)
        res_ctrl = execute_push_pull(res1.shape, top_idx, 10.0, create_new_face=True)
        self.assertTrue(res_ctrl.shape.isValid())
        self.assertTrue(res_ctrl.shape.isClosed())
        self.assertEqual(len(res_ctrl.shape.Faces), 10)
        self.assertAlmostEqual(res_ctrl.shape.Volume, 150000.0, places=2)

    def test_push_pull_blind_pocket_and_through_holes(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.imprinting import imprint_edges_on_shape
        from sketchprint.geometry.primitives import make_circle_edge, make_rectangle_edges
        from sketchprint.geometry.push_pull_ops import execute_push_pull

        box = self.Part.makeBox(100.0, 50.0, 20.0)

        # 1. Imprint 40x20 rectangle on top face (z=20)
        rect_edges = make_rectangle_edges((30.0, 15.0, 20.0), (70.0, 35.0, 20.0))
        imp_rect = imprint_edges_on_shape(box, rect_edges)
        inner_rect_idx = min(
            (i for i, f in enumerate(imp_rect.shape.Faces) if abs(f.CenterOfMass.z - 20.0) < 1e-4),
            key=lambda i: imp_rect.shape.Faces[i].Area,
        )

        # Blind pocket -10mm -> Volume = 100000 - 40*20*10 = 92000
        res_pocket = execute_push_pull(imp_rect.shape, inner_rect_idx, -10.0)
        self.assertFalse(res_pocket.through_hole)
        self.assertTrue(res_pocket.shape.isValid())
        self.assertTrue(res_pocket.shape.isClosed())
        self.assertAlmostEqual(res_pocket.shape.Volume, 92000.0, places=2)

        # Through-hole -20mm -> Volume = 100000 - 40*20*20 = 84000, 10 faces
        res_thru_rect = execute_push_pull(imp_rect.shape, inner_rect_idx, -20.0)
        self.assertTrue(res_thru_rect.through_hole)
        self.assertTrue(res_thru_rect.shape.isValid())
        self.assertTrue(res_thru_rect.shape.isClosed())
        self.assertEqual(len(res_thru_rect.shape.Faces), 10)
        self.assertAlmostEqual(res_thru_rect.shape.Volume, 84000.0, places=2)

        # 2. Analytical circular through-hole (r=10, pushed -20mm) -> 7 faces, GeomCylinder preserved
        circ = make_circle_edge((50.0, 25.0, 20.0), (0.0, 0.0, 1.0), 10.0)
        imp_circ = imprint_edges_on_shape(box, [circ])
        inner_circ_idx = min(
            (i for i, f in enumerate(imp_circ.shape.Faces) if abs(f.CenterOfMass.z - 20.0) < 1e-4),
            key=lambda i: imp_circ.shape.Faces[i].Area,
        )
        res_thru_circ = execute_push_pull(imp_circ.shape, inner_circ_idx, -20.0)
        self.assertTrue(res_thru_circ.through_hole)
        self.assertTrue(res_thru_circ.shape.isValid())
        self.assertTrue(res_thru_circ.shape.isClosed())
        self.assertEqual(len(res_thru_circ.shape.Faces), 7)
        expected_vol = 100000.0 - (math.pi * 100.0 * 20.0)
        self.assertAlmostEqual(res_thru_circ.shape.Volume, expected_vol, places=1)
        self.assertTrue(
            any(f.Surface.TypeId == "Part::GeomCylinder" for f in res_thru_circ.shape.Faces)
        )

        # 3. Multi-thickness stepped solid: 10mm shelf (x=0..50, z=0..10) + 30mm body (x=50..100, z=0..30)
        b_shelf = self.Part.makeBox(50.0, 50.0, 10.0)
        b_tall = self.Part.makeBox(50.0, 50.0, 30.0)
        b_tall.translate(self.FreeCAD.Vector(50.0, 0.0, 0.0))
        stepped = b_shelf.fuse(b_tall).removeSplitter()
        circ_shelf = make_circle_edge((25.0, 25.0, 10.0), (0.0, 0.0, 1.0), 8.0)
        imp_step = imprint_edges_on_shape(stepped, [circ_shelf])
        shelf_circ_idx = min(
            (i for i, f in enumerate(imp_step.shape.Faces) if abs(f.CenterOfMass.z - 10.0) < 1e-4),
            key=lambda i: imp_step.shape.Faces[i].Area,
        )
        res_step_hole = execute_push_pull(imp_step.shape, shelf_circ_idx, -10.0)
        self.assertTrue(res_step_hole.through_hole)
        self.assertTrue(res_step_hole.shape.isValid())
        self.assertTrue(res_step_hole.shape.isClosed())
        step_expected = (50 * 50 * 10 + 50 * 50 * 30) - (math.pi * 64.0 * 10.0)
        self.assertAlmostEqual(res_step_hole.shape.Volume, step_expected, places=1)

    def test_push_pull_curved_face_guard_and_tool_post_adjust_and_repeat(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.face_utils import NonPlanarFaceError
        from sketchprint.objects.solid_proxy import create_sketchprint_solid
        from sketchprint.tools.push_pull_tool import PushPullTool

        doc = self._new_doc("TestPPToolDoc")

        # Curved face guard
        cyl = self.Part.makeCylinder(10.0, 20.0)
        cyl_solid = create_sketchprint_solid(doc, "CylSolid", shape=cyl)
        cyl_idx = next(
            i for i, f in enumerate(cyl_solid.Shape.Faces) if f.Surface.TypeId == "Part::GeomCylinder"
        )
        pp = PushPullTool()
        pp.activate(doc=doc)
        with self.assertRaises(NonPlanarFaceError):
            pp.start_push_pull(cyl_solid, cyl_idx, 5.0)
        self.assertAlmostEqual(cyl_solid.Shape.Volume, cyl.Volume, places=3)

        # PostAdjust via VCB (15 -> 25 in UndoCount == 1) + Double-click repeat
        box = self.Part.makeBox(40.0, 40.0, 10.0)
        solid = create_sketchprint_solid(doc, "BoxSolid", shape=box)
        doc.recompute()
        top_idx = max(range(len(solid.Shape.Faces)), key=lambda i: solid.Shape.Faces[i].CenterOfMass.z)

        pp.start_push_pull(solid, top_idx, 15.0)
        self.assertAlmostEqual(solid.Shape.Volume, 40.0 * 40.0 * 25.0, places=2)
        self.assertEqual(doc.UndoCount, 1)

        pp.on_vcb_commit("25")
        self.assertAlmostEqual(solid.Shape.Volume, 40.0 * 40.0 * 35.0, places=2)
        self.assertEqual(doc.UndoCount, 1)

        # Double-click repeat (+25 again -> height 60)
        top_idx2 = max(range(len(solid.Shape.Faces)), key=lambda i: solid.Shape.Faces[i].CenterOfMass.z)
        pp.repeat_last_push_pull(solid, top_idx2)
        self.assertAlmostEqual(solid.Shape.Volume, 40.0 * 40.0 * 60.0, places=2)
        # Tree stays clean with 1 SketchPrint::Solid (plus CylSolid)
        self.assertEqual(len([o for o in doc.Objects if getattr(o, "SketchPrintType", None) == "Solid"]), 2)
        pp.deactivate()

    def test_eraser_coplanar_healing_shift_soft_and_sweep_cancel(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.imprinting import imprint_edges_on_shape
        from sketchprint.geometry.primitives import make_line_edge, make_rectangle_face
        from sketchprint.objects.solid_proxy import apply_erase_to_solid, create_sketchprint_solid
        from sketchprint.tools.eraser_tool import EraserTool

        doc = self._new_doc("TestEraserDoc")

        # 1. Split standalone 100x50 face -> heal middle edge -> 1 face (Area 5000, 4 edges)
        rect = make_rectangle_face((0, 0, 0), (100, 50, 0))
        split_res = imprint_edges_on_shape(rect, [make_line_edge((50, 0, 0), (50, 50, 0))])
        self.assertEqual(len(split_res.shape.Faces), 2)
        solid_2d = create_sketchprint_solid(doc, "Plane2D", shape=split_res.shape)
        mid_edge_idx = next(
            i
            for i, e in enumerate(solid_2d.Shape.Edges)
            if abs(e.CenterOfMass.x - 50.0) < 1e-4 and abs(e.Length - 50.0) < 1e-4
        )

        # EraserTool sweep cancel (Esc) leaves 2 faces intact
        eraser = EraserTool()
        eraser.activate(doc=doc)
        eraser.begin_sweep(solid_2d, soft_smooth=False)
        eraser.sweep_edge(mid_edge_idx)
        eraser.on_escape()
        self.assertEqual(len(solid_2d.Shape.Faces), 2)

        # Shift soft/smooth marks SoftEdges without destroying B-Rep faces
        apply_erase_to_solid(solid_2d, [mid_edge_idx], soft_smooth=True)
        self.assertEqual(len(solid_2d.Shape.Faces), 2)
        self.assertEqual(len(solid_2d.SoftEdges), 1)

        # Commit sweep heals the 2 coplanar faces back into 1 clean face
        eraser.begin_sweep(solid_2d, soft_smooth=False)
        eraser.sweep_edge(mid_edge_idx)
        eraser.commit_sweep()
        self.assertEqual(len(solid_2d.Shape.Faces), 1)
        self.assertEqual(len(solid_2d.Shape.Edges), 4)
        self.assertAlmostEqual(solid_2d.Shape.Area, 5000.0, places=2)

        # 2. Split top face of 3D box (6 -> 7 faces) -> erase split edge -> back to 6 faces valid/closed
        box = self.Part.makeBox(100.0, 50.0, 20.0)
        box_split = imprint_edges_on_shape(box, [make_line_edge((50, 0, 20), (50, 50, 20))])
        self.assertEqual(len(box_split.shape.Faces), 7)
        solid_3d = create_sketchprint_solid(doc, "Box3D", shape=box_split.shape)
        top_mid_idx = next(
            i
            for i, e in enumerate(solid_3d.Shape.Edges)
            if abs(e.CenterOfMass.x - 50.0) < 1e-4
            and abs(e.CenterOfMass.z - 20.0) < 1e-4
            and abs(e.Length - 50.0) < 1e-4
        )
        eraser.erase_edges(solid_3d, [top_mid_idx], soft_smooth=False)
        self.assertEqual(len(solid_3d.Shape.Faces), 6)
        self.assertTrue(solid_3d.Shape.isValid())
        self.assertTrue(solid_3d.Shape.isClosed())

        # 3. Erasing outer boundary edge of standalone face removes dependent face
        outer_idx = 0
        eraser.erase_edges(solid_2d, [outer_idx], soft_smooth=False)
        self.assertEqual(len(solid_2d.Shape.Faces), 0)
        eraser.deactivate()

    def test_move_copy_arrays_and_subshape_deformation(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.direct_transforms import move_subshape_in_solid
        from sketchprint.objects.solid_proxy import create_sketchprint_solid
        from sketchprint.tools.transform_tools import MoveTool

        doc = self._new_doc("TestMoveDoc")
        box = self.Part.makeBox(20.0, 20.0, 20.0)
        solid = create_sketchprint_solid(doc, "MoveBox", shape=box)
        doc.recompute()

        move = MoveTool()
        move.activate(doc=doc)

        # 1. Pure move translates solid cleanly
        move.execute_move_or_copy(solid, (30.0, 0.0, 0.0), copy=False)
        self.assertAlmostEqual(solid.Shape.BoundBox.XMin, 30.0, places=4)
        self.assertAlmostEqual(solid.Shape.BoundBox.XMax, 50.0, places=4)

        # 2. Move + Ctrl copy 200mm -> PostAdjust /4 -> PostAdjust *3 in 1 Undo step
        doc2 = self._new_doc("TestMoveArrayDoc")
        box2 = self.Part.makeBox(10.0, 10.0, 10.0)
        solid2 = create_sketchprint_solid(doc2, "ArrayBox", shape=box2)
        doc2.recompute()

        move2 = MoveTool()
        move2.activate(doc=doc2)
        move2.toggle_copy_mode()
        self.assertTrue(move2.copy_mode)
        move2.execute_move_or_copy(solid2, (200.0, 0.0, 0.0))
        self.assertEqual(len(solid2.Shape.Solids), 2)
        self.assertEqual(doc2.UndoCount, 1)

        # /4 -> 5 solids spaced by 50mm (x = 0, 50, 100, 150, 200)
        move2.on_vcb_commit("/4")
        self.assertEqual(len(solid2.Shape.Solids), 5)
        xs_div = sorted(s.BoundBox.XMin for s in solid2.Shape.Solids)
        for idx_x, expected_x in enumerate((0.0, 50.0, 100.0, 150.0, 200.0)):
            self.assertAlmostEqual(xs_div[idx_x], expected_x, places=3)
        self.assertEqual(doc2.UndoCount, 1)

        # *3 -> 4 solids spaced by 200mm (x = 0, 200, 400, 600)
        move2.on_vcb_commit("*3")
        self.assertEqual(len(solid2.Shape.Solids), 4)
        xs_mul = sorted(s.BoundBox.XMin for s in solid2.Shape.Solids)
        for idx_x, expected_x in enumerate((0.0, 200.0, 400.0, 600.0)):
            self.assertAlmostEqual(xs_mul[idx_x], expected_x, places=3)
        self.assertEqual(doc2.UndoCount, 1)
        move2.deactivate()
        move.deactivate()

        # 3. Direct edge deformation breaking quad planarity -> auto-triangulates into valid solid
        deform_box = self.Part.makeBox(20.0, 20.0, 20.0)
        # Pick top edge along x=20, z=20 (parallel to Y) and lift by +10 in Z -> sloped roof + auto-triangulated side quads
        target_edge_idx = next(
            i
            for i, e in enumerate(deform_box.Edges)
            if abs(e.CenterOfMass.x - 20.0) < 1e-4 and abs(e.CenterOfMass.z - 20.0) < 1e-4
        )
        res_def = move_subshape_in_solid(deform_box, (0.0, 0.0, 10.0), edge_indices=[target_edge_idx])
        self.assertTrue(res_def.shape.isValid())
        self.assertTrue(res_def.shape.isClosed())
        self.assertAlmostEqual(res_def.shape.BoundBox.ZMax, 30.0, places=3)
        # Volume of 20x20x20 + 20x20x10/2 triangular wedge = 8000 + 2000 = 10000
        self.assertAlmostEqual(res_def.shape.Volume, 10000.0, places=1)


if __name__ == "__main__":
    unittest.main()
