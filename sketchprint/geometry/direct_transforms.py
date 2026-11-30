"""Headless B-Rep Move, Copy, Linear Arrays (*N /N), and Subshape Deformation (RF-010)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from sketchprint.geometry.face_utils import (
    GeometryError,
    get_face_plane,
    get_outward_face_normal,
    is_planar_face,
    map_faces_by_geometry,
    to_fc_vec,
)
from sketchprint.geometry.push_pull_ops import execute_push_pull
from sketchprint.geometry.tolerances import COPLANAR_TOL, MIN_FACE_AREA, VERTEX_TOL


def _part() -> Any:
    import Part  # type: ignore

    return Part


@dataclass
class MoveCopyResult:
    shape: Any
    face_mapping: Dict[int, int]
    instance_count: int
    offsets: List[Tuple[float, float, float]]


def compute_array_offsets(
    delta: Any,
    array_mode: Optional[str] = None,
    count: int = 1,
) -> List[Any]:
    """Compute translation vectors for single move/copy, *N multiply, or /N divide."""
    d = to_fc_vec(delta)
    if array_mode is None:
        return [d]
    n = int(count)
    if n < 1:
        raise GeometryError(f"Array count must be >= 1, got {n}")
    if array_mode == "multiply":
        return [d * float(k) for k in range(1, n + 1)]
    if array_mode == "divide":
        return [d * (float(k) / float(n)) for k in range(1, n + 1)]
    raise GeometryError(f"Unknown array_mode: {array_mode!r}")


def translate_shape(shape: Any, delta: Any) -> Any:
    """Return a translated copy of shape by delta vector."""
    if shape is None or shape.isNull():
        raise GeometryError("Cannot translate empty shape")
    copied = shape.copy()
    copied.translate(to_fc_vec(delta))
    return copied


def copy_shape_array(
    shape: Any,
    delta: Any,
    array_mode: Optional[str] = None,
    count: int = 1,
    include_original: bool = True,
) -> MoveCopyResult:
    """Create original + translated array copies as a valid Part.Compound."""
    Part = _part()
    if shape is None or shape.isNull():
        raise GeometryError("Cannot copy empty shape")

    old_faces = list(getattr(shape, "Faces", []))
    offsets = compute_array_offsets(delta, array_mode=array_mode, count=count)
    items: List[Any] = [shape.copy()] if include_original else []
    for off in offsets:
        items.append(translate_shape(shape, off))

    result_shape = items[0] if len(items) == 1 else Part.Compound(items)
    new_faces = list(getattr(result_shape, "Faces", []))
    mapping = map_faces_by_geometry(old_faces, new_faces, tol=VERTEX_TOL)
    return MoveCopyResult(
        shape=result_shape,
        face_mapping=mapping,
        instance_count=len(items),
        offsets=[(float(o.x), float(o.y), float(o.z)) for o in offsets],
    )


def _vkey(pt: Any, tol: float = VERTEX_TOL) -> Tuple[int, int, int]:
    s = 1.0 / max(tol, 1e-6)
    return (int(round(pt.x * s)), int(round(pt.y * s)), int(round(pt.z * s)))


def _face_from_points(pts: Sequence[Any]) -> Optional[Any]:
    Part = _part()
    if len(pts) < 3:
        return None
    poly = list(pts) + [pts[0]]
    wire = Part.makePolygon(poly)
    face = Part.Face(wire)
    if face.isValid() and float(face.Area) >= MIN_FACE_AREA:
        return face
    return None


def _rebuild_face_with_triangulation_fallback(
    pts: List[Any],
    tol: float = COPLANAR_TOL,
) -> List[Any]:
    """Build planar face from points, auto-triangulating if non-coplanar (PRD Section 10)."""
    if len(pts) < 3:
        return []
    if len(pts) == 3:
        f = _face_from_points(pts)
        return [f] if f is not None else []

    # Check planarity across first 3 non-collinear points
    n = None
    for i in range(1, len(pts) - 1):
        cross = (pts[i] - pts[0]).cross(pts[i + 1] - pts[0])
        if cross.Length > 1e-9:
            n = cross * (1.0 / cross.Length)
            break

    is_coplanar = True
    if n is not None:
        for pt in pts[3:]:
            if abs((pt - pts[0]).dot(n)) > max(tol, VERTEX_TOL):
                is_coplanar = False
                break

    if is_coplanar:
        f = _face_from_points(pts)
        if f is not None:
            return [f]

    # Auto-triangulate fan from vertex 0
    tris: List[Any] = []
    for i in range(1, len(pts) - 1):
        tri = _face_from_points([pts[0], pts[i], pts[i + 1]])
        if tri is not None:
            tris.append(tri)
    return tris


def _ordered_wire_points(wire: Any) -> List[Any]:
    if hasattr(wire, "OrderedVertexes"):
        ov = list(wire.OrderedVertexes)
        if len(ov) >= 3:
            return [vx.Point for vx in ov]
    # Walk edges sequentially as fallback
    edges = list(getattr(wire, "Edges", []))
    if not edges:
        return [vx.Point for vx in wire.Vertexes]
    pts = [e.Vertexes[0].Point for e in edges if e.Vertexes]
    return pts


def _deform_solid_vertices(
    solid: Any,
    moved_keys: Set[Tuple[int, int, int]],
    delta_vec: Any,
    tol: float = VERTEX_TOL,
) -> Any:
    Part = _part()
    rebuilt_faces: List[Any] = []
    for face in solid.Faces:
        wire = face.OuterWire
        pts = _ordered_wire_points(wire)
        new_pts = [
            pt + delta_vec if _vkey(pt, tol=tol) in moved_keys else pt
            for pt in pts
        ]
        rebuilt_faces.extend(_rebuild_face_with_triangulation_fallback(new_pts, tol=COPLANAR_TOL))

    if not rebuilt_faces:
        raise GeometryError("Vertex deformation produced no valid faces")

    try:
        shell = Part.Shell(rebuilt_faces)
        shell.sewShape()
        new_solid = Part.Solid(shell)
        if new_solid.isValid() and new_solid.isClosed():
            return new_solid
    except Exception:
        pass

    fused, _ = rebuilt_faces[0].generalFuse(rebuilt_faces[1:], tol)
    shell = Part.Shell(list(fused.Faces))
    shell.sewShape()
    try:
        new_solid = Part.Solid(shell)
        if new_solid.isValid() and new_solid.isClosed():
            return new_solid
    except Exception:
        pass
    if shell.isValid():
        return shell
    raise GeometryError("Deformed faces failed to form a valid solid or shell")


def move_subshape_in_solid(
    host_shape: Any,
    delta: Any,
    face_indices: Optional[Sequence[int]] = None,
    edge_indices: Optional[Sequence[int]] = None,
    copy: bool = False,
    array_mode: Optional[str] = None,
    count: int = 1,
    tol: float = VERTEX_TOL,
) -> MoveCopyResult:
    """RF-010: Move/copy whole shape or deform selected faces/edges directly in B-Rep."""
    if host_shape is None or host_shape.isNull():
        raise GeometryError("Cannot move/copy empty shape")
    d = to_fc_vec(delta)
    if d.Length <= VERTEX_TOL:
        raise GeometryError("Move distance is zero")

    # Whole-shape move or copy array
    if not face_indices and not edge_indices:
        if copy:
            return copy_shape_array(
                host_shape, d, array_mode=array_mode, count=count, include_original=True
            )
        old_faces = list(getattr(host_shape, "Faces", []))
        moved = translate_shape(host_shape, d)
        mapping = map_faces_by_geometry(old_faces, list(getattr(moved, "Faces", [])), tol=tol)
        return MoveCopyResult(
            shape=moved,
            face_mapping=mapping,
            instance_count=1,
            offsets=[(float(d.x), float(d.y), float(d.z))],
        )

    faces = list(getattr(host_shape, "Faces", []))
    edges = list(getattr(host_shape, "Edges", []))

    # Fast-path: moving a single planar face along its normal behaves identically to Push/Pull
    if (
        not copy
        and face_indices
        and len(face_indices) == 1
        and not edge_indices
    ):
        fi = face_indices[0]
        if 0 <= fi < len(faces) and is_planar_face(faces[fi]):
            solids = list(getattr(host_shape, "Solids", []))
            owner = solids[0] if len(solids) == 1 else None
            out_n = get_outward_face_normal(faces[fi], owner)
            proj = float(d.dot(out_n))
            if abs(abs(proj) - d.Length) <= COPLANAR_TOL * max(d.Length, 1.0):
                pp = execute_push_pull(host_shape, fi, proj, tol=tol)
                return MoveCopyResult(
                    shape=pp.shape,
                    face_mapping=pp.face_mapping,
                    instance_count=1,
                    offsets=[(float(d.x), float(d.y), float(d.z))],
                )

    # Arbitrary edge/face vertex deformation inside single solid
    solids = list(getattr(host_shape, "Solids", []))
    if len(solids) != 1:
        raise GeometryError("Subshape deformation requires a single target solid")

    moved_keys: Set[Tuple[int, int, int]] = set()
    for fi in face_indices or []:
        if fi < 0 or fi >= len(faces):
            raise IndexError(f"Face index {fi} out of range")
        for v in faces[fi].Vertexes:
            moved_keys.add(_vkey(v.Point, tol=tol))
    for ei in edge_indices or []:
        if ei < 0 or ei >= len(edges):
            raise IndexError(f"Edge index {ei} out of range")
        for v in edges[ei].Vertexes:
            moved_keys.add(_vkey(v.Point, tol=tol))

    old_faces = list(solids[0].Faces)
    deformed = _deform_solid_vertices(solids[0], moved_keys, d, tol=tol)
    mapping = map_faces_by_geometry(old_faces, list(getattr(deformed, "Faces", [])), tol=tol)
    return MoveCopyResult(
        shape=deformed,
        face_mapping=mapping,
        instance_count=1,
        offsets=[(float(d.x), float(d.y), float(d.z))],
    )
