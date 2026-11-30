"""Headless OpenCASCADE face utilities, coplanarity checks, and topology helpers (zero GUI imports)."""

from __future__ import annotations

from collections import deque
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from sketchprint.geometry.tolerances import COPLANAR_TOL, MIN_FACE_AREA, VERTEX_TOL


class GeometryError(RuntimeError):
    """Raised when a direct B-Rep modeling operation fails geometric validation."""


class NonPlanarFaceError(GeometryError):
    """Raised when an operation requiring a planar face receives a curved face."""


def _part() -> Any:
    import Part  # type: ignore

    return Part


def _freecad() -> Any:
    import FreeCAD  # type: ignore

    return FreeCAD


def to_fc_vec(v: Any) -> Any:
    """Convert a tuple/list/FreeCAD.Vector into a FreeCAD.Vector."""
    FreeCAD = _freecad()
    if hasattr(v, "x") and hasattr(v, "y") and hasattr(v, "z"):
        return FreeCAD.Vector(float(v.x), float(v.y), float(v.z))
    return FreeCAD.Vector(float(v[0]), float(v[1]), float(v[2]))


def _unit_vec(v: Any) -> Any:
    vec = to_fc_vec(v)
    length = vec.Length
    if length <= 1e-12:
        raise GeometryError("Zero-length vector cannot be normalized")
    return vec * (1.0 / length)


def is_planar_face(face: Any) -> bool:
    """Return True strictly for planar B-Rep faces."""
    if face is None:
        return False
    surf = getattr(face, "Surface", None)
    if surf is None:
        return False
    type_id = getattr(surf, "TypeId", "")
    if type_id == "Part::GeomPlane":
        return True
    if type_id in (
        "Part::GeomCylinder",
        "Part::GeomCone",
        "Part::GeomSphere",
        "Part::GeomToroid",
        "Part::GeomSurfaceOfRevolution",
    ):
        return False
    # Fallback for planar BSpline/Bezier faces: zero Gaussian/mean curvature and coplanar vertices
    try:
        u0, u1, v0, v1 = face.ParameterRange
        for uf in (0.25, 0.5, 0.75):
            for vf in (0.25, 0.5, 0.75):
                u = u0 + (u1 - u0) * uf
                v = v0 + (v1 - v0) * vf
                k1, k2 = face.curvatureAt(u, v)
                if abs(k1) > COPLANAR_TOL or abs(k2) > COPLANAR_TOL:
                    return False
        verts = [vx.Point for vx in getattr(face, "Vertexes", [])]
        if len(verts) >= 3:
            n = _unit_vec(face.normalAt(0.5 * (u0 + u1), 0.5 * (v0 + v1)))
            p0 = verts[0]
            for vp in verts[1:]:
                if abs((vp - p0).dot(n)) > VERTEX_TOL:
                    return False
        return True
    except Exception:
        return False


def get_face_plane(face: Any) -> Tuple[Any, Any]:
    """Return (origin_vec, unit_normal_vec) for a planar face, else raise NonPlanarFaceError."""
    if not is_planar_face(face):
        raise NonPlanarFaceError("Face is not planar (curved surface operations planned for v2.1)")
    surf = face.Surface
    u0, u1, v0, v1 = face.ParameterRange
    normal = _unit_vec(face.normalAt(0.5 * (u0 + u1), 0.5 * (v0 + v1)))
    if hasattr(surf, "Position"):
        origin = to_fc_vec(surf.Position)
    else:
        origin = to_fc_vec(face.CenterOfMass)
    return origin, normal


def are_coplanar(
    origin1: Any,
    normal1: Any,
    origin2: Any,
    normal2: Any,
    tol: float = COPLANAR_TOL,
) -> bool:
    """Return True if two planes share parallel/antiparallel normals and zero offset."""
    n1 = _unit_vec(normal1)
    n2 = _unit_vec(normal2)
    if abs(abs(n1.dot(n2)) - 1.0) > tol:
        return False
    o1 = to_fc_vec(origin1)
    o2 = to_fc_vec(origin2)
    return abs((o2 - o1).dot(n1)) <= max(tol, VERTEX_TOL)


def is_point_on_plane(
    point: Any,
    plane_origin: Any,
    plane_normal: Any,
    tol: float = VERTEX_TOL,
) -> bool:
    pt = to_fc_vec(point)
    orig = to_fc_vec(plane_origin)
    n = _unit_vec(plane_normal)
    return abs((pt - orig).dot(n)) <= tol


def is_edge_coplanar_with_face(edge: Any, face: Any, tol: float = VERTEX_TOL) -> bool:
    """Check whether all sampled points along an edge lie on the planar face's plane."""
    if not is_planar_face(face):
        return False
    origin, normal = get_face_plane(face)
    p0 = float(edge.FirstParameter)
    p1 = float(edge.LastParameter)
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        param = p0 + (p1 - p0) * frac
        pt = edge.valueAt(param)
        if not is_point_on_plane(pt, origin, normal, tol=tol):
            return False
    return True


def is_edge_on_face(edge: Any, face: Any, tol: float = VERTEX_TOL) -> bool:
    """Return True if edge is coplanar with face and touches/overlaps the face."""
    if not is_edge_coplanar_with_face(edge, face, tol=tol):
        return False
    try:
        dist = face.distToShape(edge)[0]
        return float(dist) <= tol
    except Exception:
        return False


def make_plane_basis(normal: Any, x_hint: Any = None) -> Tuple[Any, Any, Any]:
    """Return a right-handed orthonormal basis (u, v, n) for the given plane normal."""
    n = _unit_vec(normal)
    if x_hint is not None:
        hint = to_fc_vec(x_hint)
        proj = hint - n * hint.dot(n)
        if proj.Length > 1e-9:
            u = _unit_vec(proj)
            v = _unit_vec(n.cross(u))
            return u, v, n

    FreeCAD = _freecad()
    ref = FreeCAD.Vector(1.0, 0.0, 0.0) if abs(n.x) < 0.9 else FreeCAD.Vector(0.0, 1.0, 0.0)
    v = _unit_vec(n.cross(ref))
    u = _unit_vec(v.cross(n))
    return u, v, n


def _edge_matches(e1: Any, e2: Any, tol: float = VERTEX_TOL) -> bool:
    try:
        if e1.isSame(e2):
            return True
    except Exception:
        pass
    try:
        c1 = e1.CenterOfMass
        c2 = e2.CenterOfMass
        return (
            abs(e1.Length - e2.Length) <= tol
            and (c1 - c2).Length <= tol
        )
    except Exception:
        return False


def get_face_with_boundary_edges(shape: Any, face_index: int) -> Tuple[List[int], List[int]]:
    """RF-001 double-click: return ([face_index], boundary_edge_indices)."""
    faces = list(getattr(shape, "Faces", []))
    edges = list(getattr(shape, "Edges", []))
    if face_index < 0 or face_index >= len(faces):
        raise IndexError(f"Face index {face_index} out of range (0..{len(faces) - 1})")
    target = faces[face_index]
    edge_indices: List[int] = []
    for fe in target.Edges:
        for idx, se in enumerate(edges):
            if _edge_matches(fe, se) and idx not in edge_indices:
                edge_indices.append(idx)
                break
    return [face_index], sorted(edge_indices)


def get_connected_component(
    shape: Any,
    seed_face_index: Optional[int] = None,
    seed_edge_index: Optional[int] = None,
    tol: float = VERTEX_TOL,
) -> Tuple[List[int], List[int]]:
    """RF-001 triple-click: BFS over shared vertices returning connected (faces, edges)."""
    faces = list(getattr(shape, "Faces", []))
    edges = list(getattr(shape, "Edges", []))

    def _quant(pt: Any) -> Tuple[int, int, int]:
        scale = 1.0 / max(tol, 1e-6)
        return (
            int(round(pt.x * scale)),
            int(round(pt.y * scale)),
            int(round(pt.z * scale)),
        )

    vert_to_faces: Dict[Tuple[int, int, int], Set[int]] = {}
    face_verts: List[Set[Tuple[int, int, int]]] = []
    for fi, f in enumerate(faces):
        vset = {_quant(v.Point) for v in f.Vertexes}
        face_verts.append(vset)
        for vk in vset:
            vert_to_faces.setdefault(vk, set()).add(fi)

    vert_to_edges: Dict[Tuple[int, int, int], Set[int]] = {}
    edge_verts: List[Set[Tuple[int, int, int]]] = []
    for ei, e in enumerate(edges):
        vset = {_quant(v.Point) for v in e.Vertexes}
        edge_verts.append(vset)
        for vk in vset:
            vert_to_edges.setdefault(vk, set()).add(ei)

    visited_faces: Set[int] = set()
    visited_edges: Set[int] = set()
    queue: deque = deque()

    if seed_face_index is not None:
        if seed_face_index < 0 or seed_face_index >= len(faces):
            raise IndexError(f"Face index {seed_face_index} out of range")
        visited_faces.add(seed_face_index)
        for vk in face_verts[seed_face_index]:
            queue.append(vk)
    elif seed_edge_index is not None:
        if seed_edge_index < 0 or seed_edge_index >= len(edges):
            raise IndexError(f"Edge index {seed_edge_index} out of range")
        visited_edges.add(seed_edge_index)
        for vk in edge_verts[seed_edge_index]:
            queue.append(vk)
    else:
        return [], []

    seen_verts: Set[Tuple[int, int, int]] = set()
    while queue:
        vk = queue.popleft()
        if vk in seen_verts:
            continue
        seen_verts.add(vk)
        for fi in vert_to_faces.get(vk, ()):
            if fi not in visited_faces:
                visited_faces.add(fi)
                for nvk in face_verts[fi]:
                    if nvk not in seen_verts:
                        queue.append(nvk)
        for ei in vert_to_edges.get(vk, ()):
            if ei not in visited_edges:
                visited_edges.add(ei)
                for nvk in edge_verts[ei]:
                    if nvk not in seen_verts:
                        queue.append(nvk)

    return sorted(visited_faces), sorted(visited_edges)


def select_subshapes_in_box(
    shape: Any,
    box_min: Any,
    box_max: Any,
    crossing: bool,
) -> Tuple[List[int], List[int]]:
    """RF-001 box selection: containment (L->R) vs crossing/overlap (R->L)."""
    bmin = to_fc_vec(box_min)
    bmax = to_fc_vec(box_max)
    xmin, xmax = min(bmin.x, bmax.x), max(bmin.x, bmax.x)
    ymin, ymax = min(bmin.y, bmax.y), max(bmin.y, bmax.y)
    zmin, zmax = min(bmin.z, bmax.z), max(bmin.z, bmax.z)

    def _matches_bb(bb: Any) -> bool:
        if crossing:
            return not (
                bb.XMax < xmin
                or bb.XMin > xmax
                or bb.YMax < ymin
                or bb.YMin > ymax
                or bb.ZMax < zmin
                or bb.ZMin > zmax
            )
        return (
            bb.XMin >= xmin - VERTEX_TOL
            and bb.XMax <= xmax + VERTEX_TOL
            and bb.YMin >= ymin - VERTEX_TOL
            and bb.YMax <= ymax + VERTEX_TOL
            and bb.ZMin >= zmin - VERTEX_TOL
            and bb.ZMax <= zmax + VERTEX_TOL
        )

    face_idxs = [i for i, f in enumerate(getattr(shape, "Faces", [])) if _matches_bb(f.BoundBox)]
    edge_idxs = [i for i, e in enumerate(getattr(shape, "Edges", [])) if _matches_bb(e.BoundBox)]
    return face_idxs, edge_idxs


def _sample_point_on_face(face: Any) -> Any:
    try:
        u0, u1, v0, v1 = face.ParameterRange
        pt = face.valueAt(0.5 * (u0 + u1), 0.5 * (v0 + v1))
        if face.isInside(pt, VERTEX_TOL, True):
            return pt
    except Exception:
        pass
    try:
        com = face.CenterOfMass
        if face.isInside(com, VERTEX_TOL, True):
            return com
    except Exception:
        pass
    return face.CenterOfMass


def map_faces_by_geometry(
    old_faces: Sequence[Any],
    new_faces: Sequence[Any],
    tol: float = VERTEX_TOL,
) -> Dict[int, int]:
    """Map each new face index -> matching old face index for material propagation."""
    mapping: Dict[int, int] = {}
    for ni, nf in enumerate(new_faces):
        if getattr(nf, "Area", 0.0) < MIN_FACE_AREA:
            continue
        nf_planar = is_planar_face(nf)
        nf_origin, nf_normal = get_face_plane(nf) if nf_planar else (None, None)
        sample_pt = _sample_point_on_face(nf)

        best_oi: Optional[int] = None
        best_area_diff = float("inf")
        for oi, of in enumerate(old_faces):
            if nf_planar and is_planar_face(of):
                of_origin, of_normal = get_face_plane(of)
                if not are_coplanar(nf_origin, nf_normal, of_origin, of_normal, tol=COPLANAR_TOL):
                    continue
                if abs(nf_normal.dot(of_normal)) < 1.0 - COPLANAR_TOL:
                    continue
            try:
                inside = of.isInside(sample_pt, max(tol, 1e-3), True)
                if not inside:
                    dist = of.distToShape(nf.Vertexes[0])[0] if nf.Vertexes else 1e9
                    if dist > max(tol, 1e-3):
                        continue
                    # Also ensure sample point projects onto old face
                    if of.distToShape(_part().Vertex(sample_pt))[0] > max(tol, 1e-3):
                        continue
            except Exception:
                continue

            area_diff = abs(float(of.Area) - float(nf.Area))
            if area_diff < best_area_diff:
                best_area_diff = area_diff
                best_oi = oi

        if best_oi is not None:
            mapping[ni] = best_oi
    return mapping


def get_outward_face_normal(face: Any, parent_solid: Any = None) -> Any:
    """Return unit outward normal of planar face (verified against parent_solid interior)."""
    _, normal = get_face_plane(face)
    if parent_solid is None:
        return normal
    sample_pt = _sample_point_on_face(face)
    diag = float(getattr(face.BoundBox, "DiagonalLength", 10.0))
    eps = min(0.05, max(1e-3, diag * 1e-4))
    try:
        plus_in = bool(parent_solid.isInside(sample_pt + normal * eps, 1e-6, False))
        minus_in = bool(parent_solid.isInside(sample_pt - normal * eps, 1e-6, False))
        if plus_in and not minus_in:
            return normal * -1.0
    except Exception:
        pass
    return normal


def find_opposite_parallel_face(
    solid: Any,
    face_index: int,
    tol: float = COPLANAR_TOL,
) -> Optional[Tuple[int, float]]:
    """Find nearest opposite parallel planar face along -outward_normal of face_index."""
    faces = list(getattr(solid, "Faces", []))
    if face_index < 0 or face_index >= len(faces):
        raise IndexError(f"Face index {face_index} out of range")
    target = faces[face_index]
    if not is_planar_face(target):
        raise NonPlanarFaceError("Target face is not planar")

    origin, _ = get_face_plane(target)
    out_n = get_outward_face_normal(target, solid)
    sample_pt = _sample_point_on_face(target)

    best_idx: Optional[int] = None
    best_depth = float("inf")
    for idx, other in enumerate(faces):
        if idx == face_index or not is_planar_face(other):
            continue
        other_orig, _ = get_face_plane(other)
        other_n = get_outward_face_normal(other, solid)
        if other_n.dot(out_n) > -1.0 + tol:
            continue
        depth = float((origin - other_orig).dot(out_n))
        if depth <= VERTEX_TOL:
            continue
        projected = sample_pt - out_n * depth
        try:
            if other.isInside(projected, max(VERTEX_TOL, 1e-3), True):
                if depth < best_depth:
                    best_depth = depth
                    best_idx = idx
        except Exception:
            continue

    if best_idx is None:
        return None
    return best_idx, best_depth
