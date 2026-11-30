"""Headless B-Rep 2D & analytical curve primitives for SketchPrint (RF-002..RF-008)."""

from __future__ import annotations

import math
from typing import Any, List, Optional, Tuple

from sketchprint.geometry.face_utils import (
    GeometryError,
    get_face_plane,
    make_plane_basis,
    to_fc_vec,
)
from sketchprint.geometry.tolerances import MIN_FACE_AREA, VERTEX_TOL


def _part() -> Any:
    import Part  # type: ignore

    return Part


def _unit_vec(v: Any) -> Any:
    vec = to_fc_vec(v)
    if vec.Length <= 1e-12:
        raise GeometryError("Zero-length direction vector")
    return vec * (1.0 / vec.Length)


def make_line_edge(p1: Any, p2: Any) -> Any:
    """Create a B-Rep Part.Edge line segment between two distinct 3D points."""
    Part = _part()
    v1 = to_fc_vec(p1)
    v2 = to_fc_vec(p2)
    if (v2 - v1).Length <= VERTEX_TOL:
        raise GeometryError("Line endpoints are coincident within tolerance")
    return Part.makeLine(v1, v2)


def make_rectangle_edges(
    p1: Any,
    p2: Any,
    normal: Any = (0.0, 0.0, 1.0),
    u_axis: Any = None,
) -> List[Any]:
    """Create 4 coplanar Part.Edge segments for an axis/plane-aligned rectangle."""
    Part = _part()
    v1 = to_fc_vec(p1)
    v2 = to_fc_vec(p2)
    u, v, _ = make_plane_basis(normal, x_hint=u_axis)

    delta = v2 - v1
    du = delta.dot(u)
    dv = delta.dot(v)
    if abs(du) <= VERTEX_TOL or abs(dv) <= VERTEX_TOL:
        raise GeometryError("Rectangle width or height is zero")

    c0 = v1
    c1 = v1 + u * du
    c2 = v1 + u * du + v * dv
    c3 = v1 + v * dv
    return [
        Part.makeLine(c0, c1),
        Part.makeLine(c1, c2),
        Part.makeLine(c2, c3),
        Part.makeLine(c3, c0),
    ]


def make_rectangle_face(
    p1: Any,
    p2: Any,
    normal: Any = (0.0, 0.0, 1.0),
    u_axis: Any = None,
) -> Any:
    """Create a planar Part.Face rectangle."""
    Part = _part()
    edges = make_rectangle_edges(p1, p2, normal=normal, u_axis=u_axis)
    wire = Part.Wire(edges)
    face = Part.Face(wire)
    if not face.isValid() or face.Area < MIN_FACE_AREA:
        raise GeometryError("Generated rectangle face is invalid")
    return face


def _rodrigues_rotate(vec: Any, axis_unit: Any, angle_rad: float) -> Any:
    c = math.cos(angle_rad)
    s = math.sin(angle_rad)
    return vec * c + axis_unit.cross(vec) * s + axis_unit * (axis_unit.dot(vec) * (1.0 - c))


def make_rotated_rectangle_edges(
    p1: Any,
    p2: Any,
    width: float,
    tilt_angle_deg: float = 0.0,
    ref_normal: Any = (0.0, 0.0, 1.0),
) -> List[Any]:
    """RF-004: Create 4 Part.Edge segments for a rectangle with arbitrary base & tilt."""
    Part = _part()
    v1 = to_fc_vec(p1)
    v2 = to_fc_vec(p2)
    base = v2 - v1
    if base.Length <= VERTEX_TOL:
        raise GeometryError("Rotated rectangle base edge length is zero")
    if abs(width) <= VERTEX_TOL:
        raise GeometryError("Rotated rectangle width is zero")

    u = _unit_vec(base)
    n_ref = _unit_vec(ref_normal)
    perp = n_ref.cross(u)
    if perp.Length <= 1e-9:
        _, perp, _ = make_plane_basis(u)
    v0 = _unit_vec(perp)
    v_tilted = _rodrigues_rotate(v0, u, math.radians(float(tilt_angle_deg)))
    w_vec = v_tilted * float(width)

    c0 = v1
    c1 = v2
    c2 = v2 + w_vec
    c3 = v1 + w_vec
    return [
        Part.makeLine(c0, c1),
        Part.makeLine(c1, c2),
        Part.makeLine(c2, c3),
        Part.makeLine(c3, c0),
    ]


def make_circle_edge(center: Any, normal: Any, radius: float) -> Any:
    """RF-005: Create an exact analytical Part.Circle edge (zero facets)."""
    Part = _part()
    r = float(radius)
    if r <= VERTEX_TOL:
        raise GeometryError(f"Circle radius must be > {VERTEX_TOL}, got {r}")
    c = to_fc_vec(center)
    n = _unit_vec(normal)
    circle = Part.Circle(c, n, r)
    return circle.toShape()


def make_circle_face(center: Any, normal: Any, radius: float) -> Any:
    """Create a planar analytical circular Part.Face."""
    Part = _part()
    edge = make_circle_edge(center, normal, radius)
    face = Part.Face(Part.Wire([edge]))
    if not face.isValid() or face.Area < MIN_FACE_AREA:
        raise GeometryError("Generated circle face is invalid")
    return face


def make_arc_2pt_edge(
    p1: Any,
    p2: Any,
    bulge: Optional[float] = None,
    bulge_point: Any = None,
    normal: Any = (0.0, 0.0, 1.0),
    radius: Optional[float] = None,
    side_sign: float = 1.0,
) -> Any:
    """RF-006: Create an exact analytical Part.ArcOfCircle edge from 2 endpoints + bulge/radius."""
    Part = _part()
    v1 = to_fc_vec(p1)
    v2 = to_fc_vec(p2)
    chord = v2 - v1
    c_len = chord.Length
    if c_len <= VERTEX_TOL:
        raise GeometryError("Arc endpoints are coincident")

    mid_chord = (v1 + v2) * 0.5

    if bulge_point is not None:
        vmid = to_fc_vec(bulge_point)
    else:
        n = _unit_vec(normal)
        c_dir = _unit_vec(chord)
        perp = n.cross(c_dir)
        if perp.Length <= 1e-9:
            _, perp, _ = make_plane_basis(c_dir)
        perp = _unit_vec(perp)

        if radius is not None:
            r = abs(float(radius))
            half_c = 0.5 * c_len
            if r < half_c - VERTEX_TOL:
                raise GeometryError(f"Arc radius {r} smaller than half-chord {half_c}")
            sagitta = r - math.sqrt(max(0.0, r * r - half_c * half_c))
            if sagitta <= VERTEX_TOL:
                raise GeometryError("Arc sagitta is too small (degenerate straight chord)")
            sign = -1.0 if side_sign < 0 else 1.0
            vmid = mid_chord + perp * (sign * sagitta)
        elif bulge is not None:
            b = float(bulge)
            if abs(b) <= VERTEX_TOL:
                raise GeometryError("Arc bulge cannot be zero")
            vmid = mid_chord + perp * b
        else:
            raise GeometryError("Either bulge, bulge_point, or radius must be supplied")

    # Guard collinearity
    d1 = vmid - v1
    d2 = v2 - v1
    if d1.cross(d2).Length <= VERTEX_TOL * c_len:
        raise GeometryError("Arc points are collinear")

    arc = Part.ArcOfCircle(v1, vmid, v2)
    return arc.toShape()


def make_arc_3pt_edge(p1: Any, p2: Any, p3: Any) -> Any:
    """RF-006: Create an exact analytical Part.ArcOfCircle edge through 3 points."""
    Part = _part()
    v1 = to_fc_vec(p1)
    v2 = to_fc_vec(p2)
    v3 = to_fc_vec(p3)
    if (v2 - v1).Length <= VERTEX_TOL or (v3 - v2).Length <= VERTEX_TOL or (v3 - v1).Length <= VERTEX_TOL:
        raise GeometryError("Arc 3-point inputs contain coincident points")
    if (v2 - v1).cross(v3 - v1).Length <= VERTEX_TOL * (v3 - v1).Length:
        raise GeometryError("Arc 3-point inputs are collinear")
    return Part.ArcOfCircle(v1, v2, v3).toShape()


def make_polygon_edges(
    center: Any,
    normal: Any,
    radius: float,
    sides: int = 6,
    circumscribed: bool = False,
    start_dir: Any = None,
) -> List[Any]:
    """RF-007: Create N planar Part.Edge segments for a regular N-sided polygon."""
    Part = _part()
    n_sides = int(sides)
    if n_sides < 3:
        raise GeometryError(f"Polygon requires >= 3 sides, got {n_sides}")
    r = float(radius)
    if r <= VERTEX_TOL:
        raise GeometryError(f"Polygon radius must be > {VERTEX_TOL}, got {r}")

    eff_r = r / math.cos(math.pi / n_sides) if circumscribed else r
    c = to_fc_vec(center)
    u, v, _ = make_plane_basis(normal, x_hint=start_dir)

    pts = []
    for k in range(n_sides):
        ang = 2.0 * math.pi * k / n_sides
        pts.append(c + u * (eff_r * math.cos(ang)) + v * (eff_r * math.sin(ang)))

    edges = []
    for k in range(n_sides):
        edges.append(Part.makeLine(pts[k], pts[(k + 1) % n_sides]))
    return edges


def make_offset_wire(
    face_or_wire: Any,
    distance: float,
    inward: bool = True,
) -> Any:
    """RF-008: Offset a planar face outer boundary or closed wire cleanly (join=intersection)."""
    Part = _part()
    d = abs(float(distance))
    if d <= VERTEX_TOL:
        raise GeometryError(f"Offset distance must be > {VERTEX_TOL}, got {distance}")

    if isinstance(face_or_wire, Part.Face):
        origin, normal = get_face_plane(face_or_wire)
        outer_wire = face_or_wire.OuterWire
        host_area = float(face_or_wire.Area)
    elif isinstance(face_or_wire, Part.Wire):
        outer_wire = face_or_wire
        host_face = Part.Face(outer_wire)
        origin, normal = get_face_plane(host_face)
        host_area = float(host_face.Area)
    else:
        raise GeometryError("Offset target must be a planar Part.Face or closed Part.Wire")

    # Analytical fast-path for pure circular outer wire
    if len(outer_wire.Edges) == 1:
        edge = outer_wire.Edges[0]
        curve = getattr(edge, "Curve", None)
        if curve is not None and getattr(curve, "TypeId", "") == "Part::GeomCircle":
            new_r = float(curve.Radius) - d if inward else float(curve.Radius) + d
            if new_r <= VERTEX_TOL:
                raise GeometryError("Inward offset exceeds circle radius")
            c_edge = make_circle_edge(curve.Center, curve.Axis, new_r)
            return Part.Wire([c_edge])

    # General planar wire path: makeOffset2D sign can vary with wire orientation, so verify area
    candidates: List[Tuple[float, Any]] = []
    for sign in (-1.0, 1.0):
        try:
            # JoinType 2 = Intersection (clean corners without arcs); intersection=True removes self-intersections
            res = outer_wire.makeOffset2D(sign * d, 2, False, False, True)
            wires = list(getattr(res, "Wires", []))
            if not wires and isinstance(res, Part.Wire):
                wires = [res]
            for w in wires:
                if not w.isClosed():
                    continue
                f = Part.Face(w)
                if not f.isValid() or f.Area < MIN_FACE_AREA:
                    continue
                if inward and f.Area < host_area - MIN_FACE_AREA:
                    candidates.append((f.Area, w))
                elif (not inward) and f.Area > host_area + MIN_FACE_AREA:
                    candidates.append((f.Area, w))
        except Exception:
            continue

    if not candidates:
        raise GeometryError(
            f"Offset of {d} mm ({'inward' if inward else 'outward'}) collapsed or produced invalid geometry"
        )

    # Pick largest valid inward region or smallest valid outward region
    candidates.sort(key=lambda item: item[0], reverse=inward)
    return candidates[0][1]
