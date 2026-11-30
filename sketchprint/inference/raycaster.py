"""Headless 3D ray/vector math and lazy Coin3D raycaster bridge."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable, Optional, Sequence, Tuple

from sketchprint.geometry.tolerances import COPLANAR_TOL, VERTEX_TOL
from sketchprint.inference.snap_types import Vec3


def to_vec3(v: Any) -> Vec3:
    """Convert tuple/list/FreeCAD.Vector to plain (x, y, z) float tuple."""
    if hasattr(v, "x") and hasattr(v, "y") and hasattr(v, "z"):
        return (float(v.x), float(v.y), float(v.z))
    return (float(v[0]), float(v[1]), float(v[2]))


def vec_add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vec_sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vec_scale(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def vec_dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def vec_cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def vec_len_sq(a: Vec3) -> float:
    return a[0] * a[0] + a[1] * a[1] + a[2] * a[2]


def vec_len(a: Vec3) -> float:
    return math.sqrt(vec_len_sq(a))


def vec_dist(a: Vec3, b: Vec3) -> float:
    return vec_len(vec_sub(a, b))


def vec_norm(a: Vec3) -> Vec3:
    length = vec_len(a)
    if length <= 1e-12:
        raise ValueError("Cannot normalize zero-length vector")
    return (a[0] / length, a[1] / length, a[2] / length)


def any_perpendicular(normal: Vec3) -> Vec3:
    """Return a unit vector perpendicular to the given non-zero normal."""
    n = vec_norm(normal)
    ref = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
    return vec_norm(vec_cross(n, ref))


@dataclass
class CameraRay:
    """Headless representation of a 3D cursor pick ray."""

    origin: Vec3
    direction: Vec3
    world_per_px: float = 0.5
    project_fn: Optional[Callable[[Vec3], Tuple[float, float]]] = None
    cursor_px: Optional[Tuple[float, float]] = None

    def __post_init__(self) -> None:
        self.origin = to_vec3(self.origin)
        self.direction = vec_norm(to_vec3(self.direction))
        if self.world_per_px <= 0.0:
            self.world_per_px = 0.5

    def point_at(self, t: float) -> Vec3:
        return vec_add(self.origin, vec_scale(self.direction, t))

    def screen_distance_for(self, point: Vec3, world_dist: float) -> float:
        """Convert world distance to approximate or projected pixel distance."""
        if self.project_fn is not None and self.cursor_px is not None:
            px = self.project_fn(point)
            return math.hypot(px[0] - self.cursor_px[0], px[1] - self.cursor_px[1])
        return world_dist / self.world_per_px


def intersect_ray_plane(
    ray: CameraRay,
    plane_origin: Vec3,
    plane_normal: Vec3,
) -> Optional[Tuple[Vec3, float]]:
    """Return (hit_point, t) for ray intersection with plane, or None if parallel/behind."""
    n = vec_norm(plane_normal)
    denom = vec_dot(ray.direction, n)
    if abs(denom) < 1e-9:
        return None
    t = vec_dot(vec_sub(plane_origin, ray.origin), n) / denom
    if t < 0.0:
        return None
    return ray.point_at(t), t


def closest_point_ray_to_point(ray: CameraRay, pt: Vec3) -> Tuple[Vec3, float, float]:
    """Return (closest_point_on_ray, t, perpendicular_distance)."""
    diff = vec_sub(pt, ray.origin)
    t = max(0.0, vec_dot(diff, ray.direction))
    closest_on_ray = ray.point_at(t)
    dist = vec_dist(closest_on_ray, pt)
    return closest_on_ray, t, dist


def closest_points_ray_to_line(
    ray: CameraRay,
    line_origin: Vec3,
    line_dir: Vec3,
) -> Tuple[Vec3, Vec3, float]:
    """Return (point_on_ray, point_on_line, distance) between ray and infinite 3D line."""
    u = ray.direction
    v = vec_norm(line_dir)
    w0 = vec_sub(ray.origin, line_origin)
    a = vec_dot(u, u)
    b = vec_dot(u, v)
    c = vec_dot(v, v)
    d = vec_dot(u, w0)
    e = vec_dot(v, w0)
    denom = a * c - b * b
    if abs(denom) < 1e-12:
        t_ray = 0.0
        t_line = e / c if abs(c) > 1e-12 else 0.0
    else:
        t_ray = max(0.0, (b * e - c * d) / denom)
        t_line = (a * e - b * d) / denom
        if t_ray == 0.0:
            t_line = e / c if abs(c) > 1e-12 else 0.0
    p_ray = ray.point_at(t_ray)
    p_line = vec_add(line_origin, vec_scale(v, t_line))
    return p_ray, p_line, vec_dist(p_ray, p_line)


def closest_points_ray_to_segment(
    ray: CameraRay,
    seg_a: Vec3,
    seg_b: Vec3,
) -> Tuple[Vec3, Vec3, float]:
    """Return (point_on_ray, point_on_segment, distance) between ray and finite segment."""
    ab = vec_sub(seg_b, seg_a)
    ab_len_sq = vec_len_sq(ab)
    if ab_len_sq <= 1e-12:
        p_ray, _, dist = closest_point_ray_to_point(ray, seg_a)
        return p_ray, seg_a, dist

    u = ray.direction
    w0 = vec_sub(ray.origin, seg_a)
    a = vec_dot(u, u)
    b = vec_dot(u, ab)
    c = ab_len_sq
    d = vec_dot(u, w0)
    e = vec_dot(ab, w0)
    denom = a * c - b * b

    if abs(denom) < 1e-12:
        s = 0.0
        t = max(0.0, min(1.0, e / c))
    else:
        s_num = b * e - c * d
        t_num = a * e - b * d
        if s_num < 0.0:
            s_num = 0.0
            t_num = e
            t_den = c
        else:
            t_den = denom
        if t_num < 0.0:
            t_num = 0.0
            s = max(0.0, -d / a)
            t = 0.0
        elif t_num > t_den:
            t = 1.0
            s = max(0.0, (-d + b) / a)
        else:
            s = s_num / denom
            t = t_num / t_den

    p_ray = ray.point_at(s)
    p_seg = vec_add(seg_a, vec_scale(ab, t))
    return p_ray, p_seg, vec_dist(p_ray, p_seg)


def project_point_onto_line(pt: Vec3, line_origin: Vec3, line_dir: Vec3) -> Vec3:
    """Orthogonally project point onto infinite 3D line."""
    d = vec_norm(line_dir)
    t = vec_dot(vec_sub(pt, line_origin), d)
    return vec_add(line_origin, vec_scale(d, t))


def project_point_onto_plane(pt: Vec3, plane_origin: Vec3, plane_normal: Vec3) -> Vec3:
    """Orthogonally project point onto 3D plane."""
    n = vec_norm(plane_normal)
    dist = vec_dot(vec_sub(pt, plane_origin), n)
    return vec_sub(pt, vec_scale(n, dist))


def intersect_lines_3d(
    o1: Vec3,
    d1: Vec3,
    o2: Vec3,
    d2: Vec3,
    tol: float = VERTEX_TOL,
) -> Optional[Vec3]:
    """Return intersection point of two 3D lines if their closest distance <= tol."""
    u = vec_norm(d1)
    v = vec_norm(d2)
    w = vec_sub(o1, o2)
    b = vec_dot(u, v)
    denom = 1.0 - b * b
    if abs(denom) < 1e-10:
        return None
    d = vec_dot(u, w)
    e = vec_dot(v, w)
    s = (b * e - d) / denom
    t = (e - b * d) / denom
    p1 = vec_add(o1, vec_scale(u, s))
    p2 = vec_add(o2, vec_scale(v, t))
    if vec_dist(p1, p2) <= tol:
        return vec_scale(vec_add(p1, p2), 0.5)
    return None


def intersect_segments_3d(
    a1: Vec3,
    a2: Vec3,
    b1: Vec3,
    b2: Vec3,
    tol: float = VERTEX_TOL,
) -> Optional[Vec3]:
    """Return interior/boundary intersection of two finite 3D segments within tol."""
    da = vec_sub(a2, a1)
    db = vec_sub(b2, b1)
    la = vec_len(da)
    lb = vec_len(db)
    if la <= 1e-12 or lb <= 1e-12:
        return None
    u = vec_scale(da, 1.0 / la)
    v = vec_scale(db, 1.0 / lb)
    w = vec_sub(a1, b1)
    b = vec_dot(u, v)
    denom = 1.0 - b * b
    if abs(denom) < 1e-10:
        return None
    d = vec_dot(u, w)
    e = vec_dot(v, w)
    s = (b * e - d) / denom
    t = (e - b * d) / denom
    if s < -tol or s > la + tol or t < -tol or t > lb + tol:
        return None
    s_clamped = max(0.0, min(la, s))
    t_clamped = max(0.0, min(lb, t))
    p1 = vec_add(a1, vec_scale(u, s_clamped))
    p2 = vec_add(b1, vec_scale(v, t_clamped))
    if vec_dist(p1, p2) <= tol:
        return vec_scale(vec_add(p1, p2), 0.5)
    return None


def point_in_polygon_3d(
    pt: Vec3,
    polygon: Sequence[Vec3],
    normal: Vec3,
    tol: float = COPLANAR_TOL,
) -> bool:
    """2D winding/crossing test projected onto the plane orthogonal to normal."""
    if len(polygon) < 3:
        return False
    n = vec_norm(normal)
    # Check coplanarity
    if abs(vec_dot(vec_sub(pt, polygon[0]), n)) > max(tol, 1e-3):
        return False

    u = any_perpendicular(n)
    v = vec_cross(n, u)
    origin = polygon[0]

    def _proj(p: Vec3) -> Tuple[float, float]:
        d = vec_sub(p, origin)
        return vec_dot(d, u), vec_dot(d, v)

    px, py = _proj(pt)
    poly_2d = [_proj(p) for p in polygon]

    inside = False
    j = len(poly_2d) - 1
    for i in range(len(poly_2d)):
        xi, yi = poly_2d[i]
        xj, yj = poly_2d[j]
        # Boundary check
        dx, dy = xj - xi, yj - yi
        seg_sq = dx * dx + dy * dy
        if seg_sq > 1e-18:
            t = max(0.0, min(1.0, ((px - xi) * dx + (py - yi) * dy) / seg_sq))
            if math.hypot(px - (xi + t * dx), py - (yi + t * dy)) <= max(tol, 1e-4):
                return True
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / ((yj - yi) or 1e-18) + xi):
            inside = not inside
        j = i
    return inside


def ray_aabb_intersects(
    ray: CameraRay,
    bbox_min: Vec3,
    bbox_max: Vec3,
    pad: float = 0.0,
    max_dist: float = 1e6,
) -> bool:
    """Fast slab test for ray intersection with padded axis-aligned bounding box."""
    tmin = 0.0
    tmax = max_dist
    for axis in range(3):
        bmin = bbox_min[axis] - pad
        bmax = bbox_max[axis] + pad
        d = ray.direction[axis]
        o = ray.origin[axis]
        if abs(d) < 1e-12:
            if o < bmin or o > bmax:
                return False
        else:
            inv_d = 1.0 / d
            t1 = (bmin - o) * inv_d
            t2 = (bmax - o) * inv_d
            if t1 > t2:
                t1, t2 = t2, t1
            tmin = max(tmin, t1)
            tmax = min(tmax, t2)
            if tmin > tmax:
                return False
    return True


class CoinRaycaster:
    """Lazy GUI helper building CameraRay and running Coin3D SoRayPickAction."""

    def build_ray_from_view(self, view: Any, pos_x: int, pos_y: int) -> CameraRay:
        import FreeCAD  # type: ignore

        p0 = view.getPoint(pos_x, pos_y)
        # Approximate camera ray using two depth points or view direction
        view_dir = view.getViewDirection()
        p_near = to_vec3(p0)
        v_dir = vec_norm(to_vec3(view_dir))
        p_right = to_vec3(view.getPoint(pos_x + 10, pos_y))
        world_per_px = max(1e-4, vec_dist(p_near, p_right) / 10.0)
        origin = vec_sub(p_near, vec_scale(v_dir, 1000.0))

        def _project(pt: Vec3) -> Tuple[float, float]:
            sx, sy = view.getPointOnScreen(FreeCAD.Vector(*pt))
            return float(sx), float(sy)

        return CameraRay(
            origin=origin,
            direction=v_dir,
            world_per_px=world_per_px,
            project_fn=_project,
            cursor_px=(float(pos_x), float(pos_y)),
        )

    def pick_object_names(self, view: Any, pos_x: int, pos_y: int) -> list[str]:
        from pivy import coin  # type: ignore

        names: list[str] = []
        viewer = view.getViewer() if hasattr(view, "getViewer") else None
        if viewer is None:
            return names
        vp = viewer.getSoRenderManager().getViewportRegion()
        pick_action = coin.SoRayPickAction(vp)
        pick_action.setPoint(coin.SbVec2s(int(pos_x), int(pos_y)))
        pick_action.setRadius(6.0)
        pick_action.apply(view.getSceneGraph())
        for pp in pick_action.getPickedPointList():
            path = pp.getPath()
            if path is not None:
                tail = path.getTail()
                name = tail.getName().getString() if hasattr(tail, "getName") else ""
                if name:
                    names.append(name)
        return names
