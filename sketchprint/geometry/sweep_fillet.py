"""Headless B-Rep Follow Me sweep (RF-013) and Quick Fillet/Chamfer (RF-015)."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from typing import Any, Dict, List, Sequence, Set, Tuple

from sketchprint.geometry.face_utils import (
    GeometryError,
    get_face_plane,
    is_planar_face,
    map_faces_by_geometry,
)
from sketchprint.geometry.tolerances import COPLANAR_TOL, MIN_FACE_AREA, VERTEX_TOL


def _part() -> Any:
    import Part  # type: ignore

    return Part


@dataclass
class SweepResult:
    shape: Any
    path_closed: bool
    used_revolve: bool


@dataclass
class FilletChamferResult:
    shape: Any
    operation: str
    size: float
    edge_count: int
    face_mapping: Dict[int, int]


def _normalize_profile(profile_face_or_wire: Any) -> Tuple[Any, Any]:
    Part = _part()
    if isinstance(profile_face_or_wire, Part.Face):
        face = profile_face_or_wire
        wire = face.OuterWire
        return face, wire
    if isinstance(profile_face_or_wire, Part.Wire):
        if not profile_face_or_wire.isClosed():
            raise GeometryError("Follow Me profile wire must be closed")
        face = Part.Face(profile_face_or_wire)
        if not face.isValid() or float(face.Area) < MIN_FACE_AREA:
            raise GeometryError("Follow Me profile face is invalid")
        return face, profile_face_or_wire
    raise GeometryError("Follow Me profile must be a Part.Face or closed Part.Wire")


def _normalize_path(path_edges_or_wire: Any) -> Any:
    Part = _part()
    if isinstance(path_edges_or_wire, Part.Wire):
        return path_edges_or_wire
    if isinstance(path_edges_or_wire, Part.Face):
        return path_edges_or_wire.OuterWire
    if isinstance(path_edges_or_wire, Part.Edge):
        return Part.Wire([path_edges_or_wire])
    edges = list(path_edges_or_wire)
    if not edges:
        raise GeometryError("Follow Me path cannot be empty")
    groups = Part.sortEdges(edges)
    if not groups:
        raise GeometryError("Could not sort Follow Me path edges")
    return Part.Wire(groups[0])


def execute_follow_me(
    profile_face_or_wire: Any,
    path_edges_or_wire: Any,
    tol: float = VERTEX_TOL,
) -> SweepResult:
    """RF-013: Sweep a planar profile along a continuous edge path (mitered corners or revolution)."""
    profile_face, profile_wire = _normalize_profile(profile_face_or_wire)
    path_wire = _normalize_path(path_edges_or_wire)
    path_closed = bool(path_wire.isClosed())

    # Analytical revolution fast-path when path is a single circle in a plane containing the profile axis
    if len(path_wire.Edges) == 1 and is_planar_face(profile_face):
        pe = path_wire.Edges[0]
        curve = getattr(pe, "Curve", None)
        if curve is not None and getattr(curve, "TypeId", "") == "Part::GeomCircle":
            p_orig, p_norm = get_face_plane(profile_face)
            c_center = curve.Center
            c_axis = curve.Axis
            c_axis_u = c_axis * (1.0 / c_axis.Length)
            if (
                abs(p_norm.dot(c_axis_u)) <= COPLANAR_TOL
                and abs((c_center - p_orig).dot(p_norm)) <= max(tol, 1e-3)
            ):
                radial_dir = p_norm.cross(c_axis_u)
                signed_dists = [
                    float((vx.Point - c_center).dot(radial_dir))
                    for vx in profile_face.Vertexes
                ]
                all_non_neg = all(d >= -tol for d in signed_dists)
                all_non_pos = all(d <= tol for d in signed_dists)
                if all_non_neg or all_non_pos:
                    revolved = profile_face.revolve(c_center, c_axis_u, 360.0)
                    try:
                        cleaned = revolved.removeSplitter()
                        if cleaned.isValid() and cleaned.isClosed():
                            revolved = cleaned
                    except Exception:
                        pass
                    if revolved.isValid() and revolved.isClosed() and float(revolved.Volume) > MIN_FACE_AREA:
                        return SweepResult(shape=revolved, path_closed=True, used_revolve=True)

    # General pipe shell sweep with CorrectedFrenet + RightCorner (45 deg miter)
    attempts = (
        (False, 1),  # CorrectedFrenet + RightCorner
        (True, 1),   # Frenet + RightCorner
        (False, 2),  # CorrectedFrenet + RoundCorner fallback
    )
    last_err: Exception | None = None
    for is_frenet, transition in attempts:
        try:
            swept = path_wire.makePipeShell([profile_wire], True, is_frenet, transition)
            if swept is None or swept.isNull():
                continue
            solids = list(getattr(swept, "Solids", []))
            cand = solids[0] if len(solids) == 1 else swept
            try:
                cleaned = cand.removeSplitter()
                if cleaned.isValid() and cleaned.isClosed() and float(cleaned.Volume) > MIN_FACE_AREA:
                    cand = cleaned
            except Exception:
                pass
            if cand.isValid() and cand.isClosed() and float(cand.Volume) > MIN_FACE_AREA:
                return SweepResult(shape=cand, path_closed=path_closed, used_revolve=False)
        except Exception as exc:
            last_err = exc
            continue

    raise GeometryError(f"Follow Me sweep failed to produce a valid closed solid: {last_err}")


def _edge_end_tangent(edge: Any, vertex_pt: Any, tol: float = VERTEX_TOL) -> Any:
    p0 = float(edge.FirstParameter)
    p1 = float(edge.LastParameter)
    pt_start = edge.valueAt(p0)
    pt_end = edge.valueAt(p1)
    if (pt_start - vertex_pt).Length <= tol:
        t = edge.tangentAt(p0)
        return t * (1.0 / t.Length)
    t = edge.tangentAt(p1)
    return t * (-1.0 / t.Length)


def find_tangent_edge_loop(
    shape: Any,
    seed_edge_index: int,
    angle_tol_deg: float = 2.0,
    tol: float = VERTEX_TOL,
) -> List[int]:
    """RF-015: Walk connected edges whose tangents align within angle_tol_deg."""
    edges = list(getattr(shape, "Edges", []))
    if seed_edge_index < 0 or seed_edge_index >= len(edges):
        raise IndexError(f"Edge index {seed_edge_index} out of range")

    cos_limit = math.cos(math.radians(float(angle_tol_deg)))

    def _vkey(pt: Any) -> Tuple[int, int, int]:
        s = 1.0 / max(tol, 1e-6)
        return (int(round(pt.x * s)), int(round(pt.y * s)), int(round(pt.z * s)))

    vert_edges: Dict[Tuple[int, int, int], List[int]] = {}
    for ei, e in enumerate(edges):
        for vx in e.Vertexes:
            vert_edges.setdefault(_vkey(vx.Point), []).append(ei)

    visited: Set[int] = {seed_edge_index}
    q: deque[int] = deque([seed_edge_index])
    while q:
        cur_idx = q.popleft()
        cur_e = edges[cur_idx]
        for vx in cur_e.Vertexes:
            t_cur = _edge_end_tangent(cur_e, vx.Point, tol=tol)
            for nb_idx in vert_edges.get(_vkey(vx.Point), ()):
                if nb_idx in visited:
                    continue
                nb_e = edges[nb_idx]
                t_nb = _edge_end_tangent(nb_e, vx.Point, tol=tol)
                if (-t_cur.dot(t_nb)) >= cos_limit:
                    visited.add(nb_idx)
                    q.append(nb_idx)
    return sorted(visited)


def _run_edge_modifier(
    host_shape: Any,
    edge_indices: Sequence[int],
    size: float,
    operation: str,
    tol: float = VERTEX_TOL,
) -> FilletChamferResult:
    if host_shape is None or host_shape.isNull():
        raise GeometryError(f"Cannot apply {operation} on empty shape")
    d = float(size)
    if d <= VERTEX_TOL:
        raise GeometryError(f"{operation.capitalize()} size must be > {VERTEX_TOL} mm")

    solids = list(getattr(host_shape, "Solids", []))
    if len(solids) != 1:
        raise GeometryError(f"{operation.capitalize()} requires a single closed solid")
    solid = solids[0]
    if not solid.isValid() or not solid.isClosed():
        raise GeometryError(f"Target solid must be valid and closed before {operation}")

    all_edges = list(solid.Edges)
    if not edge_indices:
        raise GeometryError(f"Select at least one edge for {operation}")

    target_edges: List[Any] = []
    seen: Set[int] = set()
    for ei in edge_indices:
        idx = int(ei)
        if idx < 0 or idx >= len(all_edges):
            raise IndexError(f"Edge index {idx} out of range (0..{len(all_edges) - 1})")
        if idx not in seen:
            seen.add(idx)
            target_edges.append(all_edges[idx])

    old_faces = list(solid.Faces)
    try:
        if operation == "fillet":
            result = solid.makeFillet(d, target_edges)
        elif operation == "chamfer":
            result = solid.makeChamfer(d, target_edges)
        else:
            raise GeometryError(f"Unsupported edge modifier: {operation}")
    except Exception as exc:
        raise GeometryError(
            f"{operation.capitalize()} of {d} mm exceeded geometric edge limit: {exc}"
        ) from exc

    if result is None or result.isNull() or not result.isValid():
        raise GeometryError(
            f"{operation.capitalize()} of {d} mm produced invalid geometry (radius/distance too large)"
        )
    res_solids = list(getattr(result, "Solids", []))
    if len(res_solids) != 1 or not res_solids[0].isClosed() or float(res_solids[0].Volume) <= MIN_FACE_AREA:
        raise GeometryError(
            f"{operation.capitalize()} of {d} mm failed to preserve a closed solid"
        )

    final_solid = res_solids[0]
    mapping = map_faces_by_geometry(old_faces, list(final_solid.Faces), tol=tol)
    return FilletChamferResult(
        shape=final_solid,
        operation=operation,
        size=d,
        edge_count=len(target_edges),
        face_mapping=mapping,
    )


def execute_fillet(
    host_shape: Any,
    edge_indices: Sequence[int],
    radius: float,
    tol: float = VERTEX_TOL,
) -> FilletChamferResult:
    """RF-015: Apply direct B-Rep fillet of radius (mm) to selected solid edges."""
    return _run_edge_modifier(host_shape, edge_indices, radius, "fillet", tol=tol)


def execute_chamfer(
    host_shape: Any,
    edge_indices: Sequence[int],
    distance: float,
    tol: float = VERTEX_TOL,
) -> FilletChamferResult:
    """RF-015: Apply direct B-Rep chamfer of distance (mm) to selected solid edges."""
    return _run_edge_modifier(host_shape, edge_indices, distance, "chamfer", tol=tol)
