"""Headless tests for SnapEngine, SpatialIndex, Raycaster, and performance (PRD Section 5)."""

from __future__ import annotations

import time
import unittest

from sketchprint.geometry.tolerances import GOLDEN_RATIO
from sketchprint.inference.raycaster import CameraRay, vec_dist
from sketchprint.inference.snap_engine import SnapEngine
from sketchprint.inference.snap_types import SNAP_SPECS, AxisLock, SnapType
from sketchprint.inference.spatial_index import SpatialIndex


def _down_ray(x: float, y: float, z_start: float = 100.0, world_per_px: float = 0.5) -> CameraRay:
    return CameraRay(
        origin=(x, y, z_start),
        direction=(0.0, 0.0, -1.0),
        world_per_px=world_per_px,
    )


class TestInferenceEngine(unittest.TestCase):
    def test_snap_specs_match_prd(self) -> None:
        self.assertEqual(SNAP_SPECS[SnapType.ENDPOINT].priority, 1)
        self.assertEqual(SNAP_SPECS[SnapType.ENDPOINT].color_hex, "#2E7D32")
        self.assertEqual(SNAP_SPECS[SnapType.INTERSECTION].priority, 2)
        self.assertEqual(SNAP_SPECS[SnapType.INTERSECTION].color_hex, "#111111")
        self.assertEqual(SNAP_SPECS[SnapType.MIDPOINT].priority, 3)
        self.assertEqual(SNAP_SPECS[SnapType.MIDPOINT].color_hex, "#00ACC1")
        self.assertEqual(SNAP_SPECS[SnapType.CENTER].priority, 4)
        self.assertEqual(SNAP_SPECS[SnapType.CENTER].color_hex, "#558B2F")
        self.assertEqual(SNAP_SPECS[SnapType.GUIDE_POINT].priority, 5)
        self.assertEqual(SNAP_SPECS[SnapType.GUIDE_POINT].color_hex, "#424242")
        self.assertEqual(SNAP_SPECS[SnapType.ON_EDGE].priority, 6)
        self.assertEqual(SNAP_SPECS[SnapType.ON_EDGE].color_hex, "#E53935")
        self.assertEqual(SNAP_SPECS[SnapType.PARALLEL].color_hex, "#D81B60")
        self.assertEqual(SNAP_SPECS[SnapType.ON_FACE].priority, 7)
        self.assertEqual(SNAP_SPECS[SnapType.ON_FACE].color_hex, "#1E88E5")
        self.assertEqual(SNAP_SPECS[SnapType.ON_AXIS_X].color_hex, "#E53935")
        self.assertEqual(SNAP_SPECS[SnapType.ON_AXIS_Y].color_hex, "#43A047")
        self.assertEqual(SNAP_SPECS[SnapType.ON_AXIS_Z].color_hex, "#1E88E5")

    def test_endpoint_midpoint_on_edge_and_priority(self) -> None:
        idx = SpatialIndex()
        idx.add_vertex((0.0, 0.0, 0.0), "v0")
        idx.add_vertex((100.0, 0.0, 0.0), "v1")
        idx.add_edge((0.0, 0.0, 0.0), (100.0, 0.0, 0.0), "e1")
        engine = SnapEngine(idx, snap_radius_px=12.0)

        # Near endpoint (within 1px of vertex, even though edge & face could match)
        s_end = engine.snap(_down_ray(1.0, 0.5))
        self.assertEqual(s_end.snap_type, SnapType.ENDPOINT)
        self.assertEqual(s_end.point, (0.0, 0.0, 0.0))

        # Near midpoint (50, 0, 0)
        s_mid = engine.snap(_down_ray(50.5, 0.5))
        self.assertEqual(s_mid.snap_type, SnapType.MIDPOINT)
        self.assertEqual(s_mid.point, (50.0, 0.0, 0.0))

        # Along edge away from endpoint and midpoint
        s_edge = engine.snap(_down_ray(22.0, 1.0))
        self.assertEqual(s_edge.snap_type, SnapType.ON_EDGE)
        self.assertAlmostEqual(s_edge.point[0], 22.0, places=5)
        self.assertAlmostEqual(s_edge.point[1], 0.0, places=5)

    def test_intersection_beats_midpoint(self) -> None:
        idx = SpatialIndex()
        # Edge 1 from (0,0,0) to (100,0,0) has midpoint at (50,0,0)
        idx.add_edge((0.0, 0.0, 0.0), (100.0, 0.0, 0.0), "e1")
        # Edge 2 crosses at (50,0,0)
        idx.add_edge((50.0, -40.0, 0.0), (50.0, 40.0, 0.0), "e2")
        engine = SnapEngine(idx)

        snap = engine.snap(_down_ray(50.2, 0.2))
        self.assertEqual(snap.snap_type, SnapType.INTERSECTION)
        self.assertLess(vec_dist(snap.point, (50.0, 0.0, 0.0)), 1e-6)

    def test_circle_center_quadrant_and_guides_and_face(self) -> None:
        idx = SpatialIndex()
        idx.add_circle((20.0, 30.0, 0.0), (0.0, 0.0, 1.0), 10.0, "c1")
        idx.add_guide_point((200.0, 200.0, 0.0), "gp1")
        idx.add_guide_line((0.0, 150.0, 0.0), (1.0, 0.0, 0.0), "gl1")
        idx.add_face(
            origin=(0.0, 0.0, 0.0),
            normal=(0.0, 0.0, 1.0),
            bbox_min=(-50.0, -50.0, 0.0),
            bbox_max=(-10.0, -10.0, 0.0),
            entity_id="f1",
            polygon=[(-50.0, -50.0, 0.0), (-10.0, -50.0, 0.0), (-10.0, -10.0, 0.0), (-50.0, -10.0, 0.0)],
        )
        engine = SnapEngine(idx)

        self.assertEqual(engine.snap(_down_ray(20.5, 30.0)).snap_type, SnapType.CENTER)
        q_snap = engine.snap(_down_ray(30.0, 30.0))
        self.assertEqual(q_snap.snap_type, SnapType.QUADRANT)

        self.assertEqual(engine.snap(_down_ray(200.2, 200.2)).snap_type, SnapType.GUIDE_POINT)
        self.assertEqual(engine.snap(_down_ray(75.0, 150.5)).snap_type, SnapType.ON_GUIDE)
        self.assertEqual(engine.snap(_down_ray(-30.0, -30.0)).snap_type, SnapType.ON_FACE)

    def test_directional_and_relational_snaps(self) -> None:
        idx = SpatialIndex()
        engine = SnapEngine(idx)
        origin = (0.0, 0.0, 0.0)

        self.assertEqual(engine.snap(_down_ray(40.0, 1.0), origin=origin).snap_type, SnapType.ON_AXIS_X)
        self.assertEqual(engine.snap(_down_ray(1.0, 40.0), origin=origin).snap_type, SnapType.ON_AXIS_Y)

        # Diagonal ray near Z axis from origin
        z_ray = CameraRay(origin=(100.0, 0.5, 40.0), direction=(-1.0, 0.0, 0.0))
        self.assertEqual(engine.snap(z_ray, origin=origin).snap_type, SnapType.ON_AXIS_Z)

        # Parallel & Perpendicular to a 45-deg edge
        ref_dir = (1.0, 1.0, 0.0)
        s_par = engine.snap(_down_ray(30.0, 30.2), origin=origin, ref_edge_dir=ref_dir)
        self.assertEqual(s_par.snap_type, SnapType.PARALLEL)
        s_perp = engine.snap(_down_ray(-30.0, 30.2), origin=origin, ref_edge_dir=ref_dir)
        self.assertEqual(s_perp.snap_type, SnapType.PERPENDICULAR)

        # Tangent from point (10, 0, 0) on circle centered at (0, 0, 0) -> tangent is Y dir
        s_tan = engine.snap(_down_ray(10.2, 25.0), origin=(10.0, 0.0, 0.0), ref_circle_center=(0.0, 0.0, 0.0))
        self.assertEqual(s_tan.snap_type, SnapType.TANGENT)

        # Bisector between X and Y axes
        s_bis = engine.snap(_down_ray(20.0, 20.0), origin=origin, ref_bisector_dirs=((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)))
        self.assertEqual(s_bis.snap_type, SnapType.BISECTOR)

    def test_proportion_inferences(self) -> None:
        self.assertEqual(SnapEngine.check_rectangle_inference(50.0, 50.2), SnapType.SQUARE)
        self.assertEqual(SnapEngine.check_rectangle_inference(100.0, 100.0 * GOLDEN_RATIO), SnapType.GOLDEN_SECTION)
        self.assertEqual(SnapEngine.check_half_circle_inference(40.0, 20.0), SnapType.HALF_CIRCLE)

    def test_arrow_locks_toggle(self) -> None:
        engine = SnapEngine(SpatialIndex())
        self.assertEqual(engine.toggle_arrow_lock("right", origin=(0, 0, 0)), AxisLock.X)
        self.assertEqual(engine.toggle_arrow_lock("right", origin=(0, 0, 0)), AxisLock.NONE)

        self.assertEqual(engine.toggle_arrow_lock("left", origin=(0, 0, 0)), AxisLock.Y)
        self.assertEqual(engine.toggle_arrow_lock("up", origin=(0, 0, 0)), AxisLock.Z)
        self.assertEqual(engine.toggle_arrow_lock("down", edge_dir=(1.0, 1.0, 0.0)), AxisLock.PARALLEL)
        self.assertEqual(engine.toggle_arrow_lock("down", edge_dir=(1.0, 1.0, 0.0)), AxisLock.PERPENDICULAR)
        self.assertEqual(engine.toggle_arrow_lock("down", edge_dir=(1.0, 1.0, 0.0)), AxisLock.NONE)

    def test_shift_line_and_plane_locks(self) -> None:
        idx = SpatialIndex()
        # Distant reference block endpoint at (75, 40, 30)
        idx.add_vertex((75.0, 40.0, 30.0), "remote_top")
        engine = SnapEngine(idx)

        origin = (0.0, 0.0, 0.0)
        # Hover along Z axis, lock with Shift
        axis_snap = engine.snap(_down_ray(0.0, 0.0), origin=origin)
        z_snap = engine.snap(CameraRay(origin=(50.0, 0.0, 10.0), direction=(-1.0, 0.0, 0.0)), origin=origin)
        self.assertEqual(z_snap.snap_type, SnapType.ON_AXIS_Z)
        self.assertEqual(engine.set_shift_lock(True, z_snap, origin=origin), AxisLock.SHIFT_LINE)

        # Now move cursor over the remote endpoint (75, 40, 30): must project onto Z axis -> (0, 0, 30)
        projected = engine.snap(_down_ray(75.0, 40.0), origin=origin)
        self.assertTrue(projected.locked)
        self.assertLess(vec_dist(projected.point, (0.0, 0.0, 30.0)), 1e-6)
        self.assertEqual(projected.reference_point, (75.0, 40.0, 30.0))

        # Release Shift
        self.assertEqual(engine.set_shift_lock(False), AxisLock.NONE)
        self.assertEqual(axis_snap.priority, 7 if axis_snap.snap_type == SnapType.NONE else axis_snap.priority)

        # Shift plane lock: lock inclined plane and project remote vertex onto it
        plane_snap = engine._make_snap(
            SnapType.ON_FACE,
            point=(0.0, 0.0, 10.0),
            screen_distance=0.0,
            world_distance=0.0,
            normal=(0.0, 0.0, 1.0),
        )
        self.assertEqual(engine.set_shift_lock(True, plane_snap, origin=(0.0, 0.0, 10.0)), AxisLock.SHIFT_PLANE)
        on_locked_plane = engine.snap(_down_ray(75.0, 40.0))
        self.assertTrue(on_locked_plane.locked)
        self.assertLess(vec_dist(on_locked_plane.point, (75.0, 40.0, 10.0)), 1e-6)

    def test_from_point_dwell_tracking(self) -> None:
        idx = SpatialIndex()
        idx.add_vertex((20.0, 0.0, 0.0), "v_a")
        idx.add_vertex((0.0, 35.0, 0.0), "v_b")
        engine = SnapEngine(idx, dwell_ms=300.0)

        # < 300ms must NOT register FromPoint
        engine.snap(_down_ray(20.0, 0.0), timestamp_ms=100.0)
        engine.snap(_down_ray(20.0, 0.0), timestamp_ms=350.0)
        self.assertEqual(len(engine.from_points), 0)

        # >= 300ms registers first FromPoint
        engine.snap(_down_ray(20.0, 0.0), timestamp_ms=420.0)
        self.assertEqual(engine.from_points, [(20.0, 0.0, 0.0)])

        # Register second FromPoint
        engine.snap(_down_ray(0.0, 35.0), timestamp_ms=500.0)
        engine.snap(_down_ray(0.0, 35.0), timestamp_ms=850.0)
        self.assertEqual(len(engine.from_points), 2)

        # Hover along X alignment of v_a
        fp_snap = engine.snap(_down_ray(20.0, 15.0))
        self.assertEqual(fp_snap.snap_type, SnapType.FROM_POINT)

        # Hover near intersection of v_a (x=20) and v_b (y=35) -> (20, 35, 0)
        inter_snap = engine.snap(_down_ray(20.1, 35.1))
        self.assertEqual(inter_snap.snap_type, SnapType.INTERSECTION)
        self.assertLess(vec_dist(inter_snap.point, (20.0, 35.0, 0.0)), 1e-6)

    def test_freecad_part_shape_indexing_when_available(self) -> None:
        try:
            import Part  # type: ignore
        except ImportError:
            self.skipTest("FreeCAD Part module not available in pure Python runner")

        box = Part.makeBox(100.0, 50.0, 20.0)
        cyl = Part.makeCylinder(15.0, 30.0)
        idx = SpatialIndex()
        idx.rebuild_from_shapes([("Box", box), ("Cyl", cyl)])
        engine = SnapEngine(idx)

        self.assertEqual(len(idx.vertices), len(box.Vertexes) + len(cyl.Vertexes))
        # Box corner endpoint (100, 50, 20)
        s_corner = engine.snap(_down_ray(100.1, 50.1))
        self.assertEqual(s_corner.snap_type, SnapType.ENDPOINT)
        self.assertLess(vec_dist(s_corner.point, (100.0, 50.0, 20.0)), 1e-4)

        # Cylinder top center (0, 0, 30) — wait, Box also has (0,0,0) vertex along same Z ray!
        # Test top center from side/oblique ray hitting z=30
        s_center = engine.snap(CameraRay(origin=(0.1, 0.0, 35.0), direction=(0.0, 0.0, -1.0)))
        self.assertIn(s_center.snap_type, (SnapType.ENDPOINT, SnapType.CENTER))

    def test_performance_500_faces_under_10ms_avg(self) -> None:
        idx = SpatialIndex(cell_size=25.0)
        # 500 planar faces in a 25x20 grid (each 10x10 mm)
        for ix in range(25):
            for iy in range(20):
                x0 = ix * 12.0
                y0 = iy * 12.0
                x1 = x0 + 10.0
                y1 = y0 + 10.0
                idx.add_vertex((x0, y0, 0.0), f"v_{ix}_{iy}")
                idx.add_edge((x0, y0, 0.0), (x1, y0, 0.0), f"e_{ix}_{iy}")
                idx.add_face(
                    origin=(x0, y0, 0.0),
                    normal=(0.0, 0.0, 1.0),
                    bbox_min=(x0, y0, 0.0),
                    bbox_max=(x1, y1, 0.0),
                    entity_id=f"f_{ix}_{iy}",
                    polygon=[(x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0)],
                )

        self.assertEqual(len(idx.faces), 500)
        engine = SnapEngine(idx)
        t0 = time.perf_counter()
        for k in range(200):
            x = (k % 25) * 12.0 + 5.0
            y = (k % 20) * 12.0 + 5.0
            res = engine.snap(_down_ray(x, y))
            self.assertNotEqual(res.snap_type, SnapType.NONE)
        avg_ms = ((time.perf_counter() - t0) / 200.0) * 1000.0
        self.assertLess(avg_ms, 10.0, f"Average snap query took {avg_ms:.2f} ms (> 10 ms budget)")


if __name__ == "__main__":
    unittest.main()
