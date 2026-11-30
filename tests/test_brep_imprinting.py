"""Headless B-Rep imprinting, analytical curves, SketchPrint::Solid, and RF-001..RF-008 tests."""

from __future__ import annotations

import math
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = str(pathlib.Path(__file__).resolve().parent.parent)


def _require_freecad() -> tuple:
    try:
        import FreeCAD  # type: ignore
        import Part  # type: ignore

        return FreeCAD, Part
    except ImportError:
        return None, None


class TestBRepImprinting(unittest.TestCase):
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

    def _new_doc(self, name: str = "TestM2Doc"):
        doc = self.FreeCAD.newDocument(name)
        doc.UndoMode = 1
        self._docs.append(doc)
        return doc

    def _skip_if_no_freecad(self) -> None:
        if self.FreeCAD is None or self.Part is None:
            self.skipTest("FreeCAD/Part not available in pure Python runner")

    def test_m2_headless_module_isolation(self) -> None:
        """Ensure M2 geometry and solid_proxy modules never import FreeCADGui/PySide6/pivy."""
        code = (
            "import sys; "
            f"sys.path.insert(0, {REPO_ROOT!r}); "
            "import sketchprint.geometry.face_utils; "
            "import sketchprint.geometry.primitives; "
            "import sketchprint.geometry.imprinting; "
            "import sketchprint.objects.solid_proxy; "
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

    def test_auto_loop_closing_lines_and_arc_d_shape(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.imprinting import imprint_edges_on_shape
        from sketchprint.geometry.primitives import make_arc_2pt_edge, make_line_edge

        # 3 open edges -> 0 faces, 3 loose edges
        e1 = make_line_edge((0, 0, 0), (100, 0, 0))
        e2 = make_line_edge((100, 0, 0), (100, 50, 0))
        e3 = make_line_edge((100, 50, 0), (0, 50, 0))
        r1 = imprint_edges_on_shape(None, [e1, e2, e3])
        self.assertEqual(len(r1.shape.Faces), 0)
        self.assertEqual(r1.loose_edge_count, 3)

        # 4th closing edge -> 1 face of area 5000 mm^2, 0 loose edges
        e4 = make_line_edge((0, 50, 0), (0, 0, 0))
        r2 = imprint_edges_on_shape(r1.shape, [e4])
        self.assertEqual(len(r2.shape.Faces), 1)
        self.assertEqual(r2.loose_edge_count, 0)
        self.assertTrue(r2.shape.isValid())
        self.assertAlmostEqual(r2.shape.Area, 5000.0, places=3)

        # D-shape from straight chord + analytical half-circle arc
        chord = make_line_edge((0, 0, 0), (0, 40, 0))
        arc = make_arc_2pt_edge((0, 0, 0), (0, 40, 0), bulge=20.0, normal=(0, 0, 1))
        self.assertEqual(arc.Curve.TypeId, "Part::GeomCircle")
        r_d = imprint_edges_on_shape(None, [chord, arc])
        self.assertEqual(len(r_d.shape.Faces), 1)
        self.assertTrue(r_d.shape.Faces[0].isValid())
        self.assertAlmostEqual(r_d.shape.Faces[0].Area, 0.5 * math.pi * 400.0, places=2)
        self.assertTrue(
            any(e.Curve.TypeId == "Part::GeomCircle" for e in r_d.shape.Edges)
        )

    def test_face_imprinting_splitting_and_near_miss_snap(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.imprinting import imprint_edges_on_shape
        from sketchprint.geometry.primitives import (
            make_circle_edge,
            make_line_edge,
            make_rectangle_edges,
            make_rectangle_face,
        )

        # 100x50 base face
        face = make_rectangle_face((0, 0, 0), (100, 50, 0))

        # Split edge-to-edge with near-miss endpoint tolerance (5e-5 mm < 1e-4)
        mid_line = make_line_edge((50, 0.00005, 0), (50, 49.99995, 0))
        res_split = imprint_edges_on_shape(face, [mid_line])
        self.assertEqual(len(res_split.shape.Faces), 2)
        self.assertTrue(res_split.shape.isValid())
        self.assertAlmostEqual(sum(f.Area for f in res_split.shape.Faces), 5000.0, places=3)

        # Second crossing line splits into 4 sub-faces (4 x 1250 mm^2)
        cross_line = make_line_edge((0, 25, 0), (100, 25, 0))
        res_4 = imprint_edges_on_shape(res_split.shape, [cross_line])
        self.assertEqual(len(res_4.shape.Faces), 4)
        for f in res_4.shape.Faces:
            self.assertAlmostEqual(f.Area, 1250.0, places=3)

        # Inner rectangle splits 100x100 face into 1600 + 8400
        sq = make_rectangle_face((0, 0, 0), (100, 100, 0))
        inner_rect = make_rectangle_edges((30, 30, 0), (70, 70, 0))
        res_rect = imprint_edges_on_shape(sq, inner_rect)
        self.assertEqual(len(res_rect.shape.Faces), 2)
        areas = sorted(f.Area for f in res_rect.shape.Faces)
        self.assertAlmostEqual(areas[0], 1600.0, places=3)
        self.assertAlmostEqual(areas[1], 8400.0, places=3)

        # Inner analytical circle (r=10) splits 100x100 face preserving GeomCircle
        circ = make_circle_edge((50, 50, 0), (0, 0, 1), 10.0)
        res_circ = imprint_edges_on_shape(sq, [circ])
        self.assertEqual(len(res_circ.shape.Faces), 2)
        c_areas = sorted(f.Area for f in res_circ.shape.Faces)
        self.assertAlmostEqual(c_areas[0], math.pi * 100.0, places=2)
        self.assertAlmostEqual(c_areas[1], 10000.0 - math.pi * 100.0, places=2)
        self.assertTrue(
            any(e.Curve.TypeId == "Part::GeomCircle" for e in res_circ.shape.Edges)
        )

    def test_imprint_on_3d_solid_top_face_keeps_solid_closed_and_valid(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.imprinting import imprint_edges_on_shape
        from sketchprint.geometry.primitives import make_circle_edge

        box = self.Part.makeBox(100.0, 50.0, 20.0)
        self.assertEqual(len(box.Faces), 6)

        circ = make_circle_edge((50.0, 25.0, 20.0), (0.0, 0.0, 1.0), 10.0)
        res = imprint_edges_on_shape(box, [circ])
        self.assertEqual(len(res.shape.Solids), 1)
        self.assertTrue(res.shape.isValid())
        self.assertTrue(res.shape.isClosed())
        self.assertEqual(len(res.shape.Faces), 7)
        self.assertAlmostEqual(res.shape.Volume, 100000.0, places=2)
        self.assertTrue(
            any(e.Curve.TypeId == "Part::GeomCircle" for e in res.shape.Edges)
        )

    def test_analytical_circle_extrusion_and_arcs_and_rotated_rect(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.primitives import (
            make_arc_2pt_edge,
            make_arc_3pt_edge,
            make_circle_face,
            make_rotated_rectangle_edges,
        )

        # Analytical circle extrusion -> Part::GeomCylinder
        c_face = make_circle_face((0, 0, 0), (0, 0, 1), 15.0)
        cyl = c_face.extrude(self.FreeCAD.Vector(0, 0, 30.0))
        self.assertTrue(cyl.isValid())
        self.assertTrue(
            any(f.Surface.TypeId == "Part::GeomCylinder" for f in cyl.Faces)
        )

        # Arc 2pt by radius & 3pt
        arc_r = make_arc_2pt_edge((0, 0, 0), (30, 0, 0), radius=25.0)
        self.assertEqual(arc_r.Curve.TypeId, "Part::GeomCircle")
        self.assertAlmostEqual(arc_r.Curve.Radius, 25.0, places=4)

        arc_3 = make_arc_3pt_edge((0, 0, 0), (10, 10, 0), (20, 0, 0))
        self.assertEqual(arc_3.Curve.TypeId, "Part::GeomCircle")
        self.assertAlmostEqual(arc_3.Curve.Radius, 10.0, places=4)

        # RF-004 Rotated rectangle tilted 30 degrees
        rot_edges = make_rotated_rectangle_edges((0, 0, 0), (40, 0, 0), width=20.0, tilt_angle_deg=30.0)
        rot_face = self.Part.Face(self.Part.Wire(rot_edges))
        self.assertTrue(rot_face.isValid())
        self.assertAlmostEqual(rot_face.Area, 800.0, places=3)
        n = rot_face.normalAt(0.5, 0.5)
        self.assertAlmostEqual(abs(n.z), math.cos(math.radians(30.0)), places=4)

    def test_offset_rectangle_l_shape_circle_and_repeat(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.imprinting import imprint_edges_on_shape, offset_face_on_shape
        from sketchprint.geometry.primitives import make_circle_face, make_line_edge
        from sketchprint.objects.solid_proxy import create_sketchprint_solid
        from sketchprint.tools.offset_tool import OffsetTool

        # Rectangle 100x60 inward offset 10 -> inner 80x40 (3200) + border (2800)
        doc = self._new_doc("TestOffsetDoc")
        rect_face = self.Part.Face(self.Part.makePolygon([
            self.FreeCAD.Vector(0, 0, 0),
            self.FreeCAD.Vector(100, 0, 0),
            self.FreeCAD.Vector(100, 60, 0),
            self.FreeCAD.Vector(0, 60, 0),
            self.FreeCAD.Vector(0, 0, 0),
        ]))
        res_rect = offset_face_on_shape(rect_face, 0, 10.0, inward=True)
        self.assertEqual(len(res_rect.shape.Faces), 2)
        areas = sorted(f.Area for f in res_rect.shape.Faces)
        self.assertAlmostEqual(areas[0], 2800.0, places=2)
        self.assertAlmostEqual(areas[1], 3200.0, places=2)

        # L-shaped concave face inward offset 5mm
        l_pts = [
            self.FreeCAD.Vector(0, 0, 0),
            self.FreeCAD.Vector(80, 0, 0),
            self.FreeCAD.Vector(80, 30, 0),
            self.FreeCAD.Vector(30, 30, 0),
            self.FreeCAD.Vector(30, 80, 0),
            self.FreeCAD.Vector(0, 80, 0),
            self.FreeCAD.Vector(0, 0, 0),
        ]
        l_face = self.Part.Face(self.Part.makePolygon(l_pts))
        res_l = offset_face_on_shape(l_face, 0, 5.0, inward=True)
        self.assertEqual(len(res_l.shape.Faces), 2)
        self.assertTrue(res_l.shape.isValid())
        self.assertAlmostEqual(sum(f.Area for f in res_l.shape.Faces), l_face.Area, places=2)

        # Circular face r=25 inward 5mm -> analytical circle r=20 + ring
        c_face = make_circle_face((0, 0, 0), (0, 0, 1), 25.0)
        res_c = offset_face_on_shape(c_face, 0, 5.0, inward=True)
        self.assertEqual(len(res_c.shape.Faces), 2)
        self.assertTrue(any(e.Curve.TypeId == "Part::GeomCircle" and abs(e.Curve.Radius - 20.0) < 1e-4 for e in res_c.shape.Edges))

        # OffsetTool double-click repeat on second face
        solid = create_sketchprint_solid(doc, "OffsetSolid", shape=rect_face)
        tool = OffsetTool(target_solid=solid)
        tool.activate(doc=doc)
        tool.start_offset(solid, 0, 10.0, inward=True)
        self.assertEqual(len(solid.Shape.Faces), 2)
        # Pick inner face (area 3200) and repeat last 10mm offset
        inner_idx = max(range(len(solid.Shape.Faces)), key=lambda i: solid.Shape.Faces[i].Area)
        tool.repeat_last_offset(solid, inner_idx)
        self.assertEqual(len(solid.Shape.Faces), 3)
        tool.deactivate()

    def test_sketchprint_solid_materials_and_fcstd_persistence(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.primitives import make_line_edge, make_rectangle_face
        from sketchprint.objects.solid_proxy import (
            apply_edges_to_solid,
            create_sketchprint_solid,
            is_sketchprint_solid,
        )

        doc = self._new_doc("TestPersistDoc")
        face = make_rectangle_face((0, 0, 0), (100, 50, 0))
        solid = create_sketchprint_solid(doc, "BaseSolid", shape=face, tag="Walls")
        solid.FaceMaterials = {"0": "PLA_Blue"}
        self.assertTrue(is_sketchprint_solid(solid))

        # Split face -> both resulting sub-faces inherit PLA_Blue
        apply_edges_to_solid(solid, [make_line_edge((50, 0, 0), (50, 50, 0))])
        self.assertEqual(len(solid.Shape.Faces), 2)
        self.assertEqual(solid.FaceMaterials.get("0"), "PLA_Blue")
        self.assertEqual(solid.FaceMaterials.get("1"), "PLA_Blue")
        doc.recompute()

        # Save & reopen .FCStd (RNF-007)
        with tempfile.TemporaryDirectory() as tmpdir:
            fcstd_path = str(pathlib.Path(tmpdir) / "test_sketchprint.FCStd")
            doc.saveAs(fcstd_path)
            doc_name = doc.Name
            self.FreeCAD.closeDocument(doc_name)
            self._docs.remove(doc)

            reopened = self.FreeCAD.openDocument(fcstd_path)
            self._docs.append(reopened)
            re_obj = reopened.getObject("BaseSolid")
            self.assertIsNotNone(re_obj)
            self.assertEqual(re_obj.SketchPrintType, "Solid")
            self.assertEqual(re_obj.Tag, "Walls")
            self.assertEqual(len(re_obj.Shape.Faces), 2)
            self.assertAlmostEqual(re_obj.Shape.Area, 5000.0, places=3)

    def test_select_tool_multi_click_box_and_modifiers(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.tools.select_tool import BoxSelectMode, SelectTool

        # Compound of two disconnected boxes: Box1 at x=[0..10], Box2 at x=[50..60]
        b1 = self.Part.makeBox(10, 10, 10)
        b2 = self.Part.makeBox(10, 10, 10)
        b2.translate(self.FreeCAD.Vector(50, 0, 0))
        comp = self.Part.Compound([b1, b2])

        sel = SelectTool()
        sel.activate()

        # 1 click -> single face
        f1, e1 = sel.select_click(comp, face_index=0, click_count=1)
        self.assertEqual(f1, {0})
        self.assertEqual(e1, set())

        # 2 clicks -> face + 4 boundary edges
        f2, e2 = sel.select_click(comp, face_index=0, click_count=2)
        self.assertEqual(f2, {0})
        self.assertEqual(len(e2), 4)

        # 3 clicks -> connected island (only 6 faces of Box1, NOT Box2)
        f3, e3 = sel.select_click(comp, face_index=0, click_count=3)
        self.assertEqual(len(f3), 6)
        self.assertEqual(len(e3), 12)

        # Shift toggle removes face 0; Ctrl adds face 6; Ctrl+Shift removes face 6
        f_shift, _ = sel.select_click(comp, face_index=0, click_count=1, shift=True)
        self.assertNotIn(0, f_shift)
        self.assertEqual(len(f_shift), 5)

        f_ctrl, _ = sel.select_click(comp, face_index=6, click_count=1, ctrl=True)
        self.assertIn(6, f_ctrl)

        f_rem, _ = sel.select_click(comp, face_index=6, click_count=1, shift=True, ctrl=True)
        self.assertNotIn(6, f_rem)

        # Box L->R containment: box covers only x=[-1..11] -> selects Box1 completely
        sel.clear_selection()
        mode_in, bf_in, _ = sel.select_box(comp, (-1, -1, -1), (11, 11, 11), start_x=0.0, end_x=100.0)
        self.assertEqual(mode_in, BoxSelectMode.CONTAINMENT)
        self.assertEqual(len(bf_in), 6)

        # Box R->L crossing touching Box1 x=5..15 -> touches Box1 faces even though not fully contained
        sel.clear_selection()
        mode_cr, bf_cr, _ = sel.select_box(comp, (5, -1, -1), (15, 11, 11), start_x=100.0, end_x=0.0)
        self.assertEqual(mode_cr, BoxSelectMode.CROSSING)
        self.assertGreaterEqual(len(bf_cr), 5)
        sel.deactivate()

    def test_m2_tools_vcb_post_adjust_atomic_undo(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.inference.raycaster import CameraRay
        from sketchprint.objects.solid_proxy import create_sketchprint_solid
        from sketchprint.tools.curve_tools import CircleTool, PolygonTool
        from sketchprint.tools.line_tool import LineTool
        from sketchprint.tools.rect_tools import RectangleTool

        # 1. RectangleTool VCB 100;45 + PostAdjust 80;50 in 1 Undo step
        doc = self._new_doc("TestToolsDoc")
        solid = create_sketchprint_solid(doc, "SketchPrint_Context")
        rect = RectangleTool(target_solid=solid)
        rect.activate(doc=doc)
        rect.on_mouse_press("left", CameraRay((0, 0, 50), (0, 0, -1)))
        rect.on_vcb_commit("100;45")
        self.assertEqual(len(solid.Shape.Faces), 1)
        self.assertAlmostEqual(solid.Shape.Area, 4500.0, places=3)
        self.assertEqual(doc.UndoCount, 1)

        rect.on_vcb_commit("80;50")
        self.assertAlmostEqual(solid.Shape.Area, 4000.0, places=3)
        self.assertEqual(doc.UndoCount, 1)
        rect.deactivate()

        # 2. PolygonTool 6s r=8 -> PostAdjust 8s in 1 Undo step
        doc2 = self._new_doc("TestPolyDoc")
        solid2 = create_sketchprint_solid(doc2, "PolyContext")
        poly = PolygonTool(target_solid=solid2)
        poly.activate(doc=doc2)
        poly.on_vcb_commit("6s")
        poly.on_mouse_press("left", CameraRay((0, 0, 50), (0, 0, -1)))
        poly.on_vcb_commit("8")
        self.assertEqual(len(solid2.Shape.Edges), 6)
        hex_area = 0.5 * 6 * (8.0 ** 2) * math.sin(2.0 * math.pi / 6.0)
        self.assertAlmostEqual(solid2.Shape.Area, hex_area, places=2)
        self.assertEqual(doc2.UndoCount, 1)

        poly.on_vcb_commit("8s")
        self.assertEqual(len(solid2.Shape.Edges), 8)
        oct_area = 0.5 * 8 * (8.0 ** 2) * math.sin(2.0 * math.pi / 8.0)
        self.assertAlmostEqual(solid2.Shape.Area, oct_area, places=2)
        self.assertEqual(doc2.UndoCount, 1)
        poly.deactivate()

        # 3. CircleTool r=15 -> PostAdjust r=20 in 1 Undo step
        doc3 = self._new_doc("TestCircleDoc")
        solid3 = create_sketchprint_solid(doc3, "CircleContext")
        circ = CircleTool(target_solid=solid3)
        circ.activate(doc=doc3)
        circ.on_mouse_press("left", CameraRay((0, 0, 50), (0, 0, -1)))
        circ.on_vcb_commit("15")
        self.assertAlmostEqual(solid3.Shape.Area, math.pi * 225.0, places=2)
        circ.on_vcb_commit("20")
        self.assertAlmostEqual(solid3.Shape.Area, math.pi * 400.0, places=2)
        self.assertEqual(doc3.UndoCount, 1)
        circ.deactivate()

        # 4. LineTool length + PostAdjust
        doc4 = self._new_doc("TestLineDoc")
        solid4 = create_sketchprint_solid(doc4, "LineContext")
        line = LineTool(target_solid=solid4)
        line.activate(doc=doc4)
        line.on_mouse_press("left", CameraRay((0, 0, 50), (0, 0, -1)))
        line.on_mouse_move(CameraRay((10, 0, 50), (0, 0, -1)))
        line.on_vcb_commit("25")
        self.assertAlmostEqual(solid4.Shape.Edges[0].Length, 25.0, places=4)
        line.on_vcb_commit("60")
        self.assertAlmostEqual(solid4.Shape.Edges[0].Length, 60.0, places=4)
        self.assertEqual(doc4.UndoCount, 1)
        line.deactivate()


if __name__ == "__main__":
    unittest.main()
