"""Headless tests for M5: Groups, Components (App::Link), Guides, Dimensions, Tags, Materials."""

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


class TestComponentsAndTags(unittest.TestCase):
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

    def _new_doc(self, name: str = "TestM5Doc"):
        doc = self.FreeCAD.newDocument(name)
        doc.UndoMode = 1
        self._docs.append(doc)
        return doc

    def _skip_if_no_freecad(self) -> None:
        if self.FreeCAD is None or self.Part is None:
            self.skipTest("FreeCAD/Part not available in pure Python runner")

    def test_m5_headless_module_isolation(self) -> None:
        """Ensure M5 object/inspector modules never import FreeCADGui/PySide6/pivy at top level."""
        code = (
            "import sys; "
            f"sys.path.insert(0, {REPO_ROOT!r}); "
            "import sketchprint.objects.group_proxy; "
            "import sketchprint.objects.component_proxy; "
            "import sketchprint.objects.context_manager; "
            "import sketchprint.objects.guide_proxy; "
            "import sketchprint.objects.tag_manager; "
            "import sketchprint.ui.entity_info_panel; "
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

    def test_group_isolation_and_explode_imprinting(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.primitives import make_line_edge, make_rectangle_face
        from sketchprint.objects.group_proxy import (
            explode_group,
            get_group_solid,
            is_sketchprint_group,
            make_group,
        )
        from sketchprint.objects.solid_proxy import apply_edges_to_solid, create_sketchprint_solid

        doc = self._new_doc("TestGroupDoc")
        root_solid = create_sketchprint_solid(
            doc, "RootSolid", shape=make_rectangle_face((0, 0, 0), (100, 50, 0))
        )
        grp_face = make_rectangle_face((0, 0, 0), (100, 50, 0))
        grp = make_group(doc, grp_face, name="IsolatedGroup")
        self.assertTrue(is_sketchprint_group(grp))
        grp_solid = get_group_solid(grp)
        self.assertEqual(len(grp_solid.Shape.Faces), 1)

        # Drawing a splitting line in root_solid does NOT split grp_solid (isolation!)
        apply_edges_to_solid(root_solid, [make_line_edge((50, 0, 0), (50, 50, 0))])
        self.assertEqual(len(root_solid.Shape.Faces), 2)
        self.assertEqual(len(grp_solid.Shape.Faces), 1)

        # Move group and explode into a clean target solid -> transformed shape imprints/merges
        grp.Placement.Base = self.FreeCAD.Vector(0, 0, 0)
        target = create_sketchprint_solid(
            doc, "TargetPlane", shape=make_rectangle_face((-20, -20, 0), (120, 70, 0))
        )
        explode_group(doc, grp, parent_solid=target)
        self.assertIsNone(doc.getObject("IsolatedGroup"))
        self.assertEqual(len(target.Shape.Faces), 2)
        self.assertAlmostEqual(sum(f.Area for f in target.Shape.Faces), 140.0 * 90.0, places=2)

    def test_components_app_link_in_place_edit_and_make_unique(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.objects.component_proxy import (
            get_component_instance_shape,
            get_component_instances,
            instantiate_component,
            make_component,
            make_unique,
        )
        from sketchprint.objects.context_manager import ContextStack
        from sketchprint.objects.solid_proxy import apply_push_pull_to_solid

        doc = self._new_doc("TestComponentsDoc")
        shelf_shape = self.Part.makeBox(800.0, 300.0, 18.0)
        comp_def, inst1 = make_component(doc, shelf_shape, component_name="Prateleira")
        inst2 = instantiate_component(
            doc, comp_def, placement=self.FreeCAD.Placement(self.FreeCAD.Vector(0, 0, 400), self.FreeCAD.Rotation())
        )
        inst3 = instantiate_component(
            doc, comp_def, placement=self.FreeCAD.Placement(self.FreeCAD.Vector(0, 0, 800), self.FreeCAD.Rotation())
        )
        doc.recompute()

        self.assertEqual(len(get_component_instances(doc, comp_def)), 3)
        for inst in (inst1, inst2, inst3):
            self.assertAlmostEqual(get_component_instance_shape(inst).Volume, 800.0 * 300.0 * 18.0, places=1)

        # Enter in-place context on inst2 -> verify world/local coordinate conversion
        ctx = ContextStack()
        frame = ctx.enter_context(doc, inst2)
        self.assertEqual(ctx.depth, 1)
        self.assertEqual(ctx.world_to_local((10.0, 20.0, 418.0)), (10.0, 20.0, 18.0))
        self.assertEqual(ctx.local_to_world((10.0, 20.0, 18.0)), (10.0, 20.0, 418.0))

        # Push/Pull +12mm on top face (z=18 -> 30mm) inside context -> ALL 3 instances update!
        active_solid = ctx.get_active_solid(doc)
        top_idx = max(
            range(len(active_solid.Shape.Faces)),
            key=lambda i: active_solid.Shape.Faces[i].CenterOfMass.z,
        )
        apply_push_pull_to_solid(active_solid, top_idx, 12.0)
        ctx.exit_context()
        self.assertTrue(ctx.is_root)
        doc.recompute()

        for inst in (inst1, inst2, inst3):
            self.assertAlmostEqual(get_component_instance_shape(inst).Volume, 800.0 * 300.0 * 30.0, places=1)

        # Make Unique on inst3 -> edit inst3 +10mm -> inst3 becomes 40mm while inst1 & inst2 remain 30mm
        new_def, inst3 = make_unique(doc, inst3)
        ctx.enter_context(doc, inst3)
        u_solid = ctx.get_active_solid(doc)
        top_u = max(
            range(len(u_solid.Shape.Faces)),
            key=lambda i: u_solid.Shape.Faces[i].CenterOfMass.z,
        )
        apply_push_pull_to_solid(u_solid, top_u, 10.0)
        ctx.exit_context()
        doc.recompute()

        self.assertAlmostEqual(get_component_instance_shape(inst1).Volume, 800.0 * 300.0 * 30.0, places=1)
        self.assertAlmostEqual(get_component_instance_shape(inst2).Volume, 800.0 * 300.0 * 30.0, places=1)
        self.assertAlmostEqual(get_component_instance_shape(inst3).Volume, 800.0 * 300.0 * 40.0, places=1)

    def test_tape_measure_guides_snapping_and_context_rescale(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.inference.raycaster import CameraRay, vec_dist
        from sketchprint.inference.snap_engine import SnapEngine
        from sketchprint.inference.snap_types import SnapType
        from sketchprint.inference.spatial_index import SpatialIndex
        from sketchprint.objects.guide_proxy import index_guides_into_spatial_index
        from sketchprint.objects.solid_proxy import create_sketchprint_solid
        from sketchprint.objects.tag_manager import TagManager
        from sketchprint.tools.measure_tools import TapeMeasureTool

        doc = self._new_doc("TestTapeDoc")
        box = self.Part.makeBox(142.0, 50.0, 20.0)
        solid = create_sketchprint_solid(doc, "ScaledBox", shape=box)

        tape = TapeMeasureTool()
        tape.activate(doc=doc)
        dist = tape.measure_distance((0.0, 0.0, 0.0), (142.0, 0.0, 0.0))
        self.assertAlmostEqual(dist, 142.0, places=4)

        gl = tape.create_parallel_guide((0.0, 0.0, 0.0), (100.0, 0.0, 0.0), (0.0, 25.0, 0.0))
        gp = tape.create_point_guide((0.0, 0.0, 0.0), (40.0, 80.0, 0.0))

        # Guides are indexed for snapping and excluded from export
        idx = SpatialIndex()
        count = index_guides_into_spatial_index(doc, idx)
        self.assertEqual(count, 2)
        engine = SnapEngine(idx)
        s_gp = engine.snap(CameraRay((40.1, 80.1, 50.0), (0.0, 0.0, -1.0)))
        self.assertEqual(s_gp.snap_type, SnapType.GUIDE_POINT)
        s_gl = engine.snap(CameraRay((75.0, 25.1, 50.0), (0.0, 0.0, -1.0)))
        self.assertEqual(s_gl.snap_type, SnapType.ON_GUIDE)

        tm = TagManager()
        export_objs = tm.get_visible_export_objects(doc, exclude_guides=True)
        self.assertIn(solid, export_objs)
        self.assertNotIn(gl, export_objs)
        self.assertNotIn(gp, export_objs)

        # Rescale context from 142mm to 200mm via VCB
        tape.measure_distance((0.0, 0.0, 0.0), (142.0, 0.0, 0.0))
        tape.on_vcb_commit("200mm")
        self.assertAlmostEqual(solid.Shape.BoundBox.XLength, 200.0, places=3)
        self.assertAlmostEqual(solid.Shape.BoundBox.YLength, 50.0 * (200.0 / 142.0), places=2)
        tape.deactivate()

    def test_protractor_and_3d_dimensions_live_update(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.inference.raycaster import CameraRay
        from sketchprint.inference.snap_engine import SnapEngine
        from sketchprint.inference.snap_types import SnapType
        from sketchprint.inference.spatial_index import SpatialIndex
        from sketchprint.objects.guide_proxy import index_guides_into_spatial_index, recompute_dimension
        from sketchprint.objects.solid_proxy import apply_scale_to_solid, create_sketchprint_solid
        from sketchprint.tools.measure_tools import Dimension3DTool, ProtractorTool

        doc = self._new_doc("TestProtractorDimDoc")

        # 1. Protractor 37.25 deg accuracy & angular GuideLine snap
        prot = ProtractorTool()
        prot.activate(doc=doc)
        ang = prot.measure_angle(
            (0.0, 0.0, 0.0),
            (10.0, 0.0, 0.0),
            (10.0 * math.cos(math.radians(37.25)), 10.0 * math.sin(math.radians(37.25)), 0.0),
        )
        self.assertAlmostEqual(ang, 37.25, places=2)
        prot.create_angular_guide((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 37.25)

        idx = SpatialIndex()
        index_guides_into_spatial_index(doc, idx)
        engine = SnapEngine(idx)
        px = 50.0 * math.cos(math.radians(37.25))
        py = 50.0 * math.sin(math.radians(37.25))
        s_ang = engine.snap(CameraRay((px, py, 50.0), (0.0, 0.0, -1.0)))
        self.assertEqual(s_ang.snap_type, SnapType.ON_GUIDE)
        prot.deactivate()

        # 2. Dimension3D linked to box vertices updates when box is stretched
        box = self.Part.makeBox(100.0, 20.0, 20.0)
        solid = create_sketchprint_solid(doc, "DimBox", shape=box)
        # Find vertex at (0,0,0) and vertex at (100,0,0)
        v0 = next(
            i for i, v in enumerate(solid.Shape.Vertexes)
            if v.Point.x < 1e-4 and v.Point.y < 1e-4 and v.Point.z < 1e-4
        )
        v1 = next(
            i for i, v in enumerate(solid.Shape.Vertexes)
            if abs(v.Point.x - 100.0) < 1e-4 and v.Point.y < 1e-4 and v.Point.z < 1e-4
        )
        dtool = Dimension3DTool()
        dtool.activate(doc=doc)
        dim = dtool.create_linear_dimension(
            solid.Shape.Vertexes[v0].Point,
            solid.Shape.Vertexes[v1].Point,
            linked_obj=solid,
            start_v_idx=v0,
            end_v_idx=v1,
        )
        self.assertAlmostEqual(dim.MeasuredValue, 100.0, places=3)

        # Stretch box in X to 160mm and recompute dimension
        apply_scale_to_solid(solid, absolute_length_mm=160.0, handle_coords=(1, 0, 0))
        new_val = recompute_dimension(dim, doc)
        self.assertAlmostEqual(new_val, 160.0, places=2)
        self.assertIn("160", dim.DisplayText)

        # Radial / Diameter dimension
        rdim = dtool.create_radial_dimension((0, 0, 0), radius=12.5, diameter=True)
        self.assertAlmostEqual(rdim.MeasuredValue, 25.0, places=3)
        self.assertTrue(rdim.DisplayText.startswith("\u00d8"))
        dtool.deactivate()

    def test_tags_visibility_export_filtering_and_persistence(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.objects.component_proxy import make_component
        from sketchprint.objects.guide_proxy import create_guide_line
        from sketchprint.objects.solid_proxy import create_sketchprint_solid
        from sketchprint.objects.tag_manager import TagManager

        doc = self._new_doc("TestTagsDoc")
        tm = TagManager()
        tm.create_tag(doc, "01_Alvenaria", color_hex="#9E9E9E")
        tm.create_tag(doc, "02_Esquadrias", color_hex="#1E88E5")
        tm.create_tag(doc, "03_Guias", color_hex="#424242")

        wall = create_sketchprint_solid(doc, "Wall", shape=self.Part.makeBox(100, 20, 50))
        window = create_sketchprint_solid(doc, "Window", shape=self.Part.makeBox(40, 10, 30))
        guide = create_guide_line(doc, (0, 0, 0), (1, 0, 0))
        comp_def, comp_inst = make_component(doc, self.Part.makeBox(10, 10, 10), component_name="Knob")

        tm.assign_tag(doc, wall, "01_Alvenaria")
        tm.assign_tag(doc, window, "02_Esquadrias")
        tm.assign_tag(doc, guide, "03_Guias")
        tm.assign_tag(doc, comp_inst, "01_Alvenaria")

        # Hide 02_Esquadrias -> window excluded, wall + comp_inst included, guide + comp_def excluded
        tm.set_tag_visibility(doc, "02_Esquadrias", False)
        vis = tm.get_visible_export_objects(doc, exclude_guides=True)
        self.assertIn(wall, vis)
        self.assertIn(comp_inst, vis)
        self.assertNotIn(window, vis)
        self.assertNotIn(guide, vis)
        self.assertNotIn(comp_def, vis)

        # Save & reopen .FCStd preserves tags and visibility
        with tempfile.TemporaryDirectory() as tmpdir:
            path = str(pathlib.Path(tmpdir) / "tags_test.FCStd")
            doc.saveAs(path)
            dname = doc.Name
            self.FreeCAD.closeDocument(dname)
            self._docs.remove(doc)

            reopened = self.FreeCAD.openDocument(path)
            self._docs.append(reopened)
            tags_after = {t.name: t for t in tm.list_tags(reopened)}
            self.assertIn("02_Esquadrias", tags_after)
            self.assertFalse(tags_after["02_Esquadrias"].visible)
            re_win = reopened.getObject("Window")
            self.assertFalse(tm.is_object_visible(reopened, re_win))

    def test_paint_bucket_propagation_eyedropper_and_entity_info(self) -> None:
        self._skip_if_no_freecad()
        from sketchprint.geometry.primitives import make_line_edge, make_rectangle_face
        from sketchprint.objects.component_proxy import instantiate_component, make_component
        from sketchprint.objects.group_proxy import make_group
        from sketchprint.objects.solid_proxy import (
            apply_edges_to_solid,
            apply_push_pull_to_solid,
            create_sketchprint_solid,
        )
        from sketchprint.tools.paint_tool import PaintBucketTool, resolve_face_material
        from sketchprint.ui.entity_info_panel import inspect_entity

        doc = self._new_doc("TestPaintDoc")
        solid = create_sketchprint_solid(
            doc, "Board", shape=make_rectangle_face((0, 0, 0), (100, 50, 0))
        )

        paint = PaintBucketTool()
        paint.activate(doc=doc)
        paint.set_material("Carvalho")
        paint.paint_face(solid, 0)
        self.assertEqual(resolve_face_material(solid, 0), "Carvalho")

        # Split face -> both sub-faces inherit Carvalho; Push/Pull -> extruded solid keeps Carvalho
        apply_edges_to_solid(solid, [make_line_edge((50, 0, 0), (50, 50, 0))])
        self.assertEqual(resolve_face_material(solid, 0), "Carvalho")
        self.assertEqual(resolve_face_material(solid, 1), "Carvalho")
        apply_push_pull_to_solid(solid, 0, 18.0)
        self.assertTrue(any(v == "Carvalho" for v in solid.FaceMaterials.values()))

        # Group MaterialOverride applies to unpainted faces while painted face keeps its own
        box_solid = create_sketchprint_solid(doc, "BoxInGroup", shape=self.Part.makeBox(20, 20, 20))
        grp = make_group(doc, box_solid, name="PaintedGroup")
        paint.paint_face(box_solid, 0, material_key="Carvalho")
        paint.paint_object(grp, material_key="MDF_Branco")
        self.assertEqual(resolve_face_material(box_solid, 0, parent_override=grp.MaterialOverride), "Carvalho")
        self.assertEqual(resolve_face_material(box_solid, 1, parent_override=grp.MaterialOverride), "MDF_Branco")

        # Alt Eyedropper picks Carvalho on face 0 and MDF_Branco on face 1
        self.assertEqual(paint.eyedropper_pick(box_solid, face_index=0, parent_override=grp.MaterialOverride), "Carvalho")
        self.assertEqual(paint.active_material, "Carvalho")
        self.assertEqual(paint.eyedropper_pick(box_solid, face_index=1, parent_override=grp.MaterialOverride), "MDF_Branco")
        self.assertEqual(paint.active_material, "MDF_Branco")
        paint.deactivate()

        # Entity Info inspection for Face, Group, and ComponentInstance
        info_face = inspect_entity(doc, box_solid, face_index=0)
        self.assertEqual(info_face.entity_type, "Face")
        self.assertAlmostEqual(info_face.area_mm2, 400.0, places=2)
        self.assertEqual(info_face.material, "Carvalho")

        info_grp = inspect_entity(doc, grp)
        self.assertEqual(info_grp.entity_type, "Group")
        self.assertAlmostEqual(info_grp.volume_mm3, 8000.0, places=2)
        self.assertEqual(info_grp.material, "MDF_Branco")

        comp_def, inst_a = make_component(doc, self.Part.makeBox(10, 10, 10), component_name="Peg")
        instantiate_component(doc, comp_def)
        doc.recompute()
        info_comp = inspect_entity(doc, inst_a)
        self.assertEqual(info_comp.entity_type, "ComponentInstance")
        self.assertEqual(info_comp.instance_count, 2)
        self.assertAlmostEqual(info_comp.volume_mm3, 1000.0, places=2)


if __name__ == "__main__":
    unittest.main()
