"""3D Inference & Snap Engine with Shift/arrow locks and FromPoint dwell tracking (PRD Section 5)."""

from __future__ import annotations

import math
from typing import List, Optional, Tuple

from sketchprint.geometry.tolerances import (
    FROM_POINT_DWELL_MS,
    GOLDEN_RATIO,
    SNAP_SCREEN_RADIUS_PX,
    VERTEX_TOL,
)
from sketchprint.inference.raycaster import (
    CameraRay,
    closest_point_ray_to_point,
    closest_points_ray_to_line,
    closest_points_ray_to_segment,
    intersect_lines_3d,
    intersect_ray_plane,
    intersect_segments_3d,
    point_in_polygon_3d,
    project_point_onto_line,
    project_point_onto_plane,
    to_vec3,
    vec_add,
    vec_cross,
    vec_dist,
    vec_dot,
    vec_len,
    vec_norm,
    vec_scale,
    vec_sub,
)
from sketchprint.inference.snap_types import (
    SNAP_SPECS,
    AxisLock,
    SnapResult,
    SnapType,
    Vec3,
)
from sketchprint.inference.spatial_index import IndexedFace, SpatialIndex

AXIS_X: Vec3 = (1.0, 0.0, 0.0)
AXIS_Y: Vec3 = (0.0, 1.0, 0.0)
AXIS_Z: Vec3 = (0.0, 0.0, 1.0)


def _point_inside_indexed_face(pt: Vec3, face: IndexedFace) -> bool:
    if face.part_face is not None:
        try:
            import FreeCAD  # type: ignore

            return bool(face.part_face.isInside(FreeCAD.Vector(*pt), VERTEX_TOL, True))
        except Exception:
            pass
    if face.polygon is not None and len(face.polygon) >= 3:
        return point_in_polygon_3d(pt, face.polygon, face.normal)
    # Fallback AABB containment
    tol = 1e-3
    return (
        face.bbox_min[0] - tol <= pt[0] <= face.bbox_max[0] + tol
        and face.bbox_min[1] - tol <= pt[1] <= face.bbox_max[1] + tol
        and face.bbox_min[2] - tol <= pt[2] <= face.bbox_max[2] + tol
    )


class SnapEngine:
    """Resolves 3D inference snaps, keyboard locks, and FromPoint hover tracking."""

    def __init__(
        self,
        spatial_index: SpatialIndex,
        snap_radius_px: float = SNAP_SCREEN_RADIUS_PX,
        dwell_ms: float = FROM_POINT_DWELL_MS,
    ) -> None:
        self.spatial_index = spatial_index
        self.snap_radius_px = float(snap_radius_px)
        self.dwell_ms = float(dwell_ms)

        self.active_lock: AxisLock = AxisLock.NONE
        self.locked_origin: Optional[Vec3] = None
        self.locked_direction: Optional[Vec3] = None
        self.locked_plane_normal: Optional[Vec3] = None
        self.shift_lock_active: bool = False

        self.from_points: List[Vec3] = []
        self._hover_point: Optional[Vec3] = None
        self._hover_start_ms: Optional[float] = None

    def clear_locks(self) -> None:
        self.active_lock = AxisLock.NONE
        self.locked_origin = None
        self.locked_direction = None
        self.locked_plane_normal = None
        self.shift_lock_active = False

    def clear_from_points(self) -> None:
        self.from_points.clear()
        self._hover_point = None
        self._hover_start_ms = None

    def toggle_arrow_lock(
        self,
        arrow: str,
        edge_dir: Optional[Vec3] = None,
        face_normal: Optional[Vec3] = None,
        origin: Optional[Vec3] = None,
    ) -> AxisLock:
        """Toggle X/Y/Z or Parallel/Perpendicular/Normal arrow key lock (PRD Section 5.2)."""
        key = arrow.lower()
        orig = to_vec3(origin) if origin is not None else None

        if key == "right":
            if self.active_lock == AxisLock.X:
                self.clear_locks()
            else:
                self.active_lock = AxisLock.X
                self.locked_direction = AXIS_X
                self.locked_plane_normal = None
                self.locked_origin = orig
        elif key == "left":
            if self.active_lock == AxisLock.Y:
                self.clear_locks()
            else:
                self.active_lock = AxisLock.Y
                self.locked_direction = AXIS_Y
                self.locked_plane_normal = None
                self.locked_origin = orig
        elif key == "up":
            if self.active_lock == AxisLock.Z:
                self.clear_locks()
            else:
                self.active_lock = AxisLock.Z
                self.locked_direction = AXIS_Z
                self.locked_plane_normal = None
                self.locked_origin = orig
        elif key == "down":
            if edge_dir is not None:
                edir = vec_norm(to_vec3(edge_dir))
                if self.active_lock not in (AxisLock.PARALLEL, AxisLock.PERPENDICULAR):
                    self.active_lock = AxisLock.PARALLEL
                    self.locked_direction = edir
                    self.locked_plane_normal = None
                    self.locked_origin = orig
                elif self.active_lock == AxisLock.PARALLEL:
                    up = AXIS_Z if abs(vec_dot(edir, AXIS_Z)) < 0.99 else AXIS_X
                    self.active_lock = AxisLock.PERPENDICULAR
                    self.locked_direction = vec_norm(vec_cross(edir, up))
                    self.locked_plane_normal = None
                    self.locked_origin = orig
                else:
                    self.clear_locks()
            elif face_normal is not None:
                if self.active_lock == AxisLock.FACE_NORMAL:
                    self.clear_locks()
                else:
                    self.active_lock = AxisLock.FACE_NORMAL
                    self.locked_direction = vec_norm(to_vec3(face_normal))
                    self.locked_plane_normal = None
                    self.locked_origin = orig
            else:
                self.clear_locks()

        return self.active_lock

    def set_shift_lock(
        self,
        pressed: bool,
        current_snap: Optional[SnapResult] = None,
        origin: Optional[Vec3] = None,
    ) -> AxisLock:
        """Hold Shift to lock current inferred direction or face plane (PRD Section 5.2)."""
        if not pressed:
            if self.active_lock in (AxisLock.SHIFT_LINE, AxisLock.SHIFT_PLANE):
                self.clear_locks()
            self.shift_lock_active = False
            return self.active_lock

        self.shift_lock_active = True
        if current_snap is None:
            return self.active_lock

        orig = to_vec3(origin) if origin is not None else current_snap.point
        if current_snap.direction is not None:
            self.active_lock = AxisLock.SHIFT_LINE
            self.locked_direction = vec_norm(current_snap.direction)
            self.locked_plane_normal = None
            self.locked_origin = orig
        elif current_snap.normal is not None:
            self.active_lock = AxisLock.SHIFT_PLANE
            self.locked_plane_normal = vec_norm(current_snap.normal)
            self.locked_direction = None
            self.locked_origin = current_snap.point
        elif current_snap.snap_type == SnapType.ON_AXIS_X:
            self.active_lock = AxisLock.SHIFT_LINE
            self.locked_direction = AXIS_X
            self.locked_plane_normal = None
            self.locked_origin = orig
        elif current_snap.snap_type == SnapType.ON_AXIS_Y:
            self.active_lock = AxisLock.SHIFT_LINE
            self.locked_direction = AXIS_Y
            self.locked_plane_normal = None
            self.locked_origin = orig
        elif current_snap.snap_type == SnapType.ON_AXIS_Z:
            self.active_lock = AxisLock.SHIFT_LINE
            self.locked_direction = AXIS_Z
            self.locked_plane_normal = None
            self.locked_origin = orig
        return self.active_lock

    def update_hover(self, snap_result: SnapResult, timestamp_ms: float) -> None:
        """Register FromPoint reference when cursor dwells >= dwell_ms on a point snap."""
        dwell_types = {
            SnapType.ENDPOINT,
            SnapType.MIDPOINT,
            SnapType.CENTER,
            SnapType.QUADRANT,
            SnapType.INTERSECTION,
            SnapType.GUIDE_POINT,
        }
        if snap_result.snap_type not in dwell_types:
            self._hover_point = None
            self._hover_start_ms = None
            return

        pt = snap_result.point
        if self._hover_point is None or vec_dist(pt, self._hover_point) > VERTEX_TOL:
            self._hover_point = pt
            self._hover_start_ms = float(timestamp_ms)
            return

        if self._hover_start_ms is not None and (timestamp_ms - self._hover_start_ms) >= self.dwell_ms:
            if not any(vec_dist(fp, pt) <= VERTEX_TOL for fp in self.from_points):
                self.from_points.append(pt)
                if len(self.from_points) > 2:
                    self.from_points.pop(0)
            self._hover_start_ms = None

    def _make_snap(
        self,
        snap_type: SnapType,
        point: Vec3,
        screen_distance: float,
        world_distance: float,
        direction: Optional[Vec3] = None,
        normal: Optional[Vec3] = None,
        entity_id: Optional[str] = None,
        reference_point: Optional[Vec3] = None,
        locked: bool = False,
    ) -> SnapResult:
        spec = SNAP_SPECS[snap_type]
        return SnapResult(
            snap_type=snap_type,
            point=point,
            priority=spec.priority,
            screen_distance=screen_distance,
            world_distance=world_distance,
            direction=direction,
            normal=normal,
            entity_id=entity_id,
            reference_point=reference_point,
            tooltip=spec.tooltip,
            color_hex=spec.color_hex,
            locked=locked,
        )

    def _collect_scene_candidates(
        self,
        ray: CameraRay,
        origin: Optional[Vec3],
        work_plane: Tuple[Vec3, Vec3],
        ref_edge_dir: Optional[Vec3],
        ref_circle_center: Optional[Vec3],
        ref_bisector_dirs: Optional[Tuple[Vec3, Vec3]],
    ) -> List[SnapResult]:
        max_world_radius = max(ray.world_per_px * self.snap_radius_px, 1e-3)
        cand = self.spatial_index.query_ray_candidates(ray, max_world_radius=max_world_radius)
        results: List[SnapResult] = []

        # 1. Endpoints
        for v in cand.vertices:
            _, _, w_dist = closest_point_ray_to_point(ray, v.point)
            s_dist = ray.screen_distance_for(v.point, w_dist)
            if s_dist <= self.snap_radius_px:
                results.append(self._make_snap(SnapType.ENDPOINT, v.point, s_dist, w_dist, entity_id=v.entity_id))

        # 2. Midpoints
        for e in cand.midpoints:
            _, _, w_dist = closest_point_ray_to_point(ray, e.midpoint)
            s_dist = ray.screen_distance_for(e.midpoint, w_dist)
            if s_dist <= self.snap_radius_px:
                results.append(self._make_snap(SnapType.MIDPOINT, e.midpoint, s_dist, w_dist, entity_id=e.entity_id))

        # 3. Circle/Arc Centers & Quadrants
        for c_pt, eid in cand.centers:
            _, _, w_dist = closest_point_ray_to_point(ray, c_pt)
            s_dist = ray.screen_distance_for(c_pt, w_dist)
            if s_dist <= self.snap_radius_px:
                results.append(self._make_snap(SnapType.CENTER, c_pt, s_dist, w_dist, entity_id=eid))

        for q_pt, eid in cand.quadrants:
            _, _, w_dist = closest_point_ray_to_point(ray, q_pt)
            s_dist = ray.screen_distance_for(q_pt, w_dist)
            if s_dist <= self.snap_radius_px:
                results.append(self._make_snap(SnapType.QUADRANT, q_pt, s_dist, w_dist, entity_id=eid))

        # 4. Guide points & lines
        for gp in cand.guide_points:
            _, _, w_dist = closest_point_ray_to_point(ray, gp.origin)
            s_dist = ray.screen_distance_for(gp.origin, w_dist)
            if s_dist <= self.snap_radius_px:
                results.append(self._make_snap(SnapType.GUIDE_POINT, gp.origin, s_dist, w_dist, entity_id=gp.entity_id))

        for gl in cand.guide_lines:
            if gl.direction is None:
                continue
            _, p_line, w_dist = closest_points_ray_to_line(ray, gl.origin, gl.direction)
            s_dist = ray.screen_distance_for(p_line, w_dist)
            if s_dist <= self.snap_radius_px:
                results.append(
                    self._make_snap(
                        SnapType.ON_GUIDE,
                        p_line,
                        s_dist,
                        w_dist,
                        direction=gl.direction,
                        entity_id=gl.entity_id,
                    )
                )

        # 5. Edges (linear segments + circles) and edge-edge intersections
        linear_edges = [e for e in cand.edges if not e.is_circle]
        for i, e1 in enumerate(linear_edges):
            for e2 in linear_edges[i + 1 :]:
                inter = intersect_segments_3d(e1.start, e1.end, e2.start, e2.end, tol=VERTEX_TOL)
                if inter is not None:
                    _, _, w_dist = closest_point_ray_to_point(ray, inter)
                    s_dist = ray.screen_distance_for(inter, w_dist)
                    if s_dist <= self.snap_radius_px:
                        results.append(
                            self._make_snap(
                                SnapType.INTERSECTION,
                                inter,
                                s_dist,
                                w_dist,
                                entity_id=f"{e1.entity_id}x{e2.entity_id}",
                            )
                        )

        for e in cand.edges:
            if e.is_circle and e.center is not None and e.normal is not None and e.radius is not None:
                hit = intersect_ray_plane(ray, e.center, e.normal)
                if hit is not None:
                    hp, _ = hit
                    radial = vec_sub(hp, e.center)
                    rlen = vec_len(radial)
                    if rlen > 1e-9:
                        on_circ = vec_add(e.center, vec_scale(radial, e.radius / rlen))
                        w_dist = vec_dist(hp, on_circ)
                        s_dist = ray.screen_distance_for(on_circ, w_dist)
                        if s_dist <= self.snap_radius_px:
                            results.append(
                                self._make_snap(
                                    SnapType.ON_EDGE,
                                    on_circ,
                                    s_dist,
                                    w_dist,
                                    normal=e.normal,
                                    entity_id=e.entity_id,
                                )
                            )
            else:
                _, p_seg, w_dist = closest_points_ray_to_segment(ray, e.start, e.end)
                s_dist = ray.screen_distance_for(p_seg, w_dist)
                if s_dist <= self.snap_radius_px:
                    seg_vec = vec_sub(e.end, e.start)
                    seg_dir = vec_norm(seg_vec) if vec_len(seg_vec) > 1e-9 else None
                    results.append(
                        self._make_snap(
                            SnapType.ON_EDGE,
                            p_seg,
                            s_dist,
                            w_dist,
                            direction=seg_dir,
                            entity_id=e.entity_id,
                        )
                    )

        # 6. Planar faces (nearest along ray)
        best_face_t = float("inf")
        best_face_snap: Optional[SnapResult] = None
        for f in cand.faces:
            hit = intersect_ray_plane(ray, f.origin, f.normal)
            if hit is None:
                continue
            hp, t = hit
            if t < best_face_t and _point_inside_indexed_face(hp, f):
                best_face_t = t
                best_face_snap = self._make_snap(
                    SnapType.ON_FACE,
                    hp,
                    0.0,
                    0.0,
                    normal=f.normal,
                    entity_id=f.entity_id,
                )
        if best_face_snap is not None:
            results.append(best_face_snap)

        # 7. FromPoint axial alignment lines and virtual intersections
        fp_axes = (AXIS_X, AXIS_Y, AXIS_Z)
        for fp in self.from_points:
            for axis_vec in fp_axes:
                _, p_line, w_dist = closest_points_ray_to_line(ray, fp, axis_vec)
                s_dist = ray.screen_distance_for(p_line, w_dist)
                if s_dist <= self.snap_radius_px:
                    results.append(
                        self._make_snap(
                            SnapType.FROM_POINT,
                            p_line,
                            s_dist,
                            w_dist,
                            direction=axis_vec,
                            reference_point=fp,
                        )
                    )

        if len(self.from_points) == 2:
            fp1, fp2 = self.from_points
            for a1 in fp_axes:
                for a2 in fp_axes:
                    inter = intersect_lines_3d(fp1, a1, fp2, a2, tol=VERTEX_TOL)
                    if inter is not None:
                        _, _, w_dist = closest_point_ray_to_point(ray, inter)
                        s_dist = ray.screen_distance_for(inter, w_dist)
                        if s_dist <= self.snap_radius_px:
                            results.append(
                                self._make_snap(
                                    SnapType.INTERSECTION,
                                    inter,
                                    s_dist,
                                    w_dist,
                                    reference_point=fp1,
                                )
                            )

        # 8. Origin-relative directional & relational snaps
        if origin is not None:
            orig = to_vec3(origin)
            for snap_type, axis_vec in (
                (SnapType.ON_AXIS_X, AXIS_X),
                (SnapType.ON_AXIS_Y, AXIS_Y),
                (SnapType.ON_AXIS_Z, AXIS_Z),
            ):
                _, p_line, w_dist = closest_points_ray_to_line(ray, orig, axis_vec)
                s_dist = ray.screen_distance_for(p_line, w_dist)
                if s_dist <= self.snap_radius_px:
                    results.append(
                        self._make_snap(
                            snap_type,
                            p_line,
                            s_dist,
                            w_dist,
                            direction=axis_vec,
                            reference_point=orig,
                        )
                    )

            if ref_edge_dir is not None:
                edir = vec_norm(to_vec3(ref_edge_dir))
                _, p_par, w_dist = closest_points_ray_to_line(ray, orig, edir)
                s_par = ray.screen_distance_for(p_par, w_dist)
                if s_par <= self.snap_radius_px:
                    results.append(
                        self._make_snap(
                            SnapType.PARALLEL,
                            p_par,
                            s_par,
                            w_dist,
                            direction=edir,
                            reference_point=orig,
                        )
                    )

                wp_normal = vec_norm(to_vec3(work_plane[1]))
                perp_raw = vec_cross(edir, wp_normal)
                if vec_len(perp_raw) > 1e-9:
                    pdir = vec_norm(perp_raw)
                    _, p_perp, w_perp = closest_points_ray_to_line(ray, orig, pdir)
                    s_perp = ray.screen_distance_for(p_perp, w_perp)
                    if s_perp <= self.snap_radius_px:
                        results.append(
                            self._make_snap(
                                SnapType.PERPENDICULAR,
                                p_perp,
                                s_perp,
                                w_perp,
                                direction=pdir,
                                reference_point=orig,
                            )
                        )

            if ref_circle_center is not None:
                c_pt = to_vec3(ref_circle_center)
                radial = vec_sub(orig, c_pt)
                wp_normal = vec_norm(to_vec3(work_plane[1]))
                tan_raw = vec_cross(wp_normal, radial)
                if vec_len(tan_raw) > 1e-9:
                    tdir = vec_norm(tan_raw)
                    _, p_tan, w_tan = closest_points_ray_to_line(ray, orig, tdir)
                    s_tan = ray.screen_distance_for(p_tan, w_tan)
                    if s_tan <= self.snap_radius_px:
                        results.append(
                            self._make_snap(
                                SnapType.TANGENT,
                                p_tan,
                                s_tan,
                                w_tan,
                                direction=tdir,
                                reference_point=orig,
                            )
                        )

            if ref_bisector_dirs is not None:
                d1 = vec_norm(to_vec3(ref_bisector_dirs[0]))
                d2 = vec_norm(to_vec3(ref_bisector_dirs[1]))
                bis = vec_add(d1, d2)
                if vec_len(bis) > 1e-9:
                    bdir = vec_norm(bis)
                    _, p_bis, w_bis = closest_points_ray_to_line(ray, orig, bdir)
                    s_bis = ray.screen_distance_for(p_bis, w_bis)
                    if s_bis <= self.snap_radius_px:
                        results.append(
                            self._make_snap(
                                SnapType.BISECTOR,
                                p_bis,
                                s_bis,
                                w_bis,
                                direction=bdir,
                                reference_point=orig,
                            )
                        )

        return results

    @staticmethod
    def _pick_best(candidates: List[SnapResult]) -> Optional[SnapResult]:
        if not candidates:
            return None
        return min(candidates, key=lambda r: (r.priority, r.screen_distance, r.world_distance))

    def snap(
        self,
        ray: CameraRay,
        origin: Optional[Vec3] = None,
        work_plane: Tuple[Vec3, Vec3] = ((0.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
        timestamp_ms: Optional[float] = None,
        ref_edge_dir: Optional[Vec3] = None,
        ref_circle_center: Optional[Vec3] = None,
        ref_bisector_dirs: Optional[Tuple[Vec3, Vec3]] = None,
    ) -> SnapResult:
        """Resolve highest-priority snap for the given camera ray and active locks."""
        wp_origin = to_vec3(work_plane[0])
        wp_normal = vec_norm(to_vec3(work_plane[1]))
        orig = to_vec3(origin) if origin is not None else None

        candidates = self._collect_scene_candidates(
            ray=ray,
            origin=orig,
            work_plane=(wp_origin, wp_normal),
            ref_edge_dir=ref_edge_dir,
            ref_circle_center=ref_circle_center,
            ref_bisector_dirs=ref_bisector_dirs,
        )
        best = self._pick_best(candidates)

        # Apply active axis or plane lock
        if self.active_lock != AxisLock.NONE:
            lock_orig = self.locked_origin or orig or wp_origin
            if self.active_lock == AxisLock.SHIFT_PLANE and self.locked_plane_normal is not None:
                p_norm = self.locked_plane_normal
                if best is not None and best.priority <= 7:
                    projected = project_point_onto_plane(best.point, lock_orig, p_norm)
                    result = self._make_snap(
                        best.snap_type,
                        projected,
                        best.screen_distance,
                        best.world_distance,
                        normal=p_norm,
                        entity_id=best.entity_id,
                        reference_point=best.point,
                        locked=True,
                    )
                else:
                    hit = intersect_ray_plane(ray, lock_orig, p_norm)
                    pt = hit[0] if hit is not None else lock_orig
                    result = self._make_snap(
                        SnapType.ON_FACE,
                        pt,
                        0.0,
                        0.0,
                        normal=p_norm,
                        reference_point=lock_orig,
                        locked=True,
                    )
                return result

            if self.locked_direction is not None:
                ldir = self.locked_direction
                snap_kind = SnapType.ON_AXIS_X
                if self.active_lock == AxisLock.Y:
                    snap_kind = SnapType.ON_AXIS_Y
                elif self.active_lock == AxisLock.Z:
                    snap_kind = SnapType.ON_AXIS_Z
                elif self.active_lock == AxisLock.PARALLEL:
                    snap_kind = SnapType.PARALLEL
                elif self.active_lock == AxisLock.PERPENDICULAR:
                    snap_kind = SnapType.PERPENDICULAR

                # Project any scene snap point onto locked line for remote alignment
                scene_point_snaps = [c for c in candidates if c.priority <= 7]
                scene_best = self._pick_best(scene_point_snaps)
                if scene_best is not None:
                    projected = project_point_onto_line(scene_best.point, lock_orig, ldir)
                    result = self._make_snap(
                        snap_kind,
                        projected,
                        scene_best.screen_distance,
                        scene_best.world_distance,
                        direction=ldir,
                        entity_id=scene_best.entity_id,
                        reference_point=scene_best.point,
                        locked=True,
                    )
                else:
                    _, p_line, w_dist = closest_points_ray_to_line(ray, lock_orig, ldir)
                    result = self._make_snap(
                        snap_kind,
                        p_line,
                        ray.screen_distance_for(p_line, w_dist),
                        w_dist,
                        direction=ldir,
                        reference_point=lock_orig,
                        locked=True,
                    )
                return result

        if best is not None:
            if timestamp_ms is not None:
                self.update_hover(best, timestamp_ms)
            return best

        # Fallback: project ray onto active work plane
        hit = intersect_ray_plane(ray, wp_origin, wp_normal)
        fallback_pt = hit[0] if hit is not None else ray.point_at(100.0)
        return self._make_snap(SnapType.NONE, fallback_pt, 0.0, 0.0, normal=wp_normal)

    @staticmethod
    def check_rectangle_inference(width: float, height: float, tol: float = 0.02) -> Optional[SnapType]:
        """Detect Square (1:1) or Golden Section (~1.618) proportions."""
        w = abs(float(width))
        h = abs(float(height))
        if w <= 1e-9 or h <= 1e-9:
            return None
        ratio = max(w, h) / min(w, h)
        if abs(ratio - 1.0) <= tol:
            return SnapType.SQUARE
        if abs(ratio - GOLDEN_RATIO) <= tol:
            return SnapType.GOLDEN_SECTION
        return None

    @staticmethod
    def check_half_circle_inference(chord_len: float, bulge: float, tol: float = 0.02) -> Optional[SnapType]:
        """Detect Half Circle when bulge ~= chord_len / 2."""
        c = abs(float(chord_len))
        b = abs(float(bulge))
        if c <= 1e-9:
            return None
        if abs((b / (c * 0.5)) - 1.0) <= tol:
            return SnapType.HALF_CIRCLE
        return None
