"""Headless B-Rep face imprinting, splitting, and auto-loop closing (RF-002..RF-008)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from sketchprint.geometry.face_utils import (
    GeometryError,
    are_coplanar,
    get_face_plane,
    is_edge_coplanar_with_face,
    is_edge_on_face,
    is_planar_face,
    is_point_on_plane,
    map_faces_by_geometry,
)
from sketchprint.geometry.primitives import make_offset_wire
from sketchprint.geometry.tolerances import COPLANAR_TOL, MIN_FACE_AREA, VERTEX_TOL


def _part() -> Any:
    import Part  # type: ignore

    return Part


@dataclass
class ImprintResult:
    shape: Any
    face_mapping: Dict[int, int]
    added_face_count: int
    split_face_count: int
    loose_edge_count: int


def _edge_signature(edge: Any, tol: float = VERTEX_TOL) -> Tuple[int, int, int, int]:
    c = edge.CenterOfMass
    s = 1.0 / max(tol, 1e-6)
    return (
        int(round(c.x * s)),
        int(round(c.y * s)),
        int(round(c.z * s)),
        int(round(edge.Length * s)),
    )


def _snap_point_to_shape(pt: Any, host_shape: Any, tol: float = VERTEX_TOL) -> Any:
    Part = _part()
    best_pt = pt
    best_dist = tol

    # Priority 1: snap to existing vertex
    for v in getattr(host_shape, "Vertexes", []):
        d = (v.Point - pt).Length
        if d <= best_dist:
            best_dist = d
            best_pt = v.Point

    if best_dist <= tol * 0.5:
        return best_pt

    # Priority 2: snap to nearest point on existing edge
    v_probe = Part.Vertex(pt)
    for e in getattr(host_shape, "Edges", []):
        try:
            d, pts, _ = v_probe.distToShape(e)
            if d <= best_dist and pts:
                best_dist = d
                best_pt = pts[0][1]
        except Exception:
            continue
    return best_pt


def snap_edges_to_shape(
    edges: Sequence[Any],
    host_shape: Any,
    tol: float = VERTEX_TOL,
) -> List[Any]:
    """Snap linear edge endpoints onto host_shape vertices/edges within tol; preserve analytical curves."""
    if host_shape is None or host_shape.isNull():
        return list(edges)
    Part = _part()
    snapped: List[Any] = []
    for e in edges:
        curve = getattr(e, "Curve", None)
        type_id = getattr(curve, "TypeId", "") if curve is not None else ""
        if type_id == "Part::GeomLine" and len(e.Vertexes) >= 2:
            p0 = e.Vertexes[0].Point
            p1 = e.Vertexes[-1].Point
            sp0 = _snap_point_to_shape(p0, host_shape, tol=tol)
            sp1 = _snap_point_to_shape(p1, host_shape, tol=tol)
            if (sp1 - sp0).Length > VERTEX_TOL:
                if (sp0 - p0).Length > 1e-12 or (sp1 - p1).Length > 1e-12:
                    snapped.append(Part.makeLine(sp0, sp1))
                else:
                    snapped.append(e)
            else:
                snapped.append(e)
        else:
            snapped.append(e)
    return snapped


def _filter_valid_faces(faces: Sequence[Any]) -> List[Any]:
    return [f for f in faces if f is not None and f.isValid() and float(f.Area) >= MIN_FACE_AREA]


def _edges_in_faces(edges: Sequence[Any], faces: Sequence[Any], tol: float = VERTEX_TOL) -> List[Any]:
    boundary_sigs = set()
    for f in faces:
        for fe in f.Edges:
            boundary_sigs.add(_edge_signature(fe, tol=tol))
    loose: List[Any] = []
    for e in edges:
        if _edge_signature(e, tol=tol) not in boundary_sigs:
            loose.append(e)
    return loose


def _split_intersecting_edges(edges: Sequence[Any], tol: float = VERTEX_TOL) -> List[Any]:
    if len(edges) <= 1:
        return list(edges)
    try:
        fused, _ = edges[0].generalFuse(list(edges[1:]), tol)
        split = list(getattr(fused, "Edges", []))
        if split:
            return split
    except Exception:
        pass
    return list(edges)


def _edge_plane(edge: Any) -> Optional[Tuple[Any, Any]]:
    curve = getattr(edge, "Curve", None)
    type_id = getattr(curve, "TypeId", "") if curve is not None else ""
    if type_id in ("Part::GeomCircle", "Part::GeomArcOfCircle"):
        return curve.Center, curve.Axis
    return None


def _group_coplanar_edges(edges: Sequence[Any], tol: float = VERTEX_TOL) -> List[List[Any]]:
    Part = _part()
    groups: List[List[Any]] = []
    remaining = list(edges)

    # First handle single closed edges (e.g. full circle) or curved planar edges
    while remaining:
        seed = remaining.pop(0)
        group = [seed]
        plane = _edge_plane(seed)

        if plane is None:
            # Check if any candidate edge defines an analytical circle/arc plane containing seed
            for cand in remaining:
                cplane = _edge_plane(cand)
                if cplane is not None:
                    origin, normal = cplane
                    p0 = seed.valueAt(seed.FirstParameter)
                    pm = seed.valueAt(0.5 * (seed.FirstParameter + seed.LastParameter))
                    p1 = seed.valueAt(seed.LastParameter)
                    if (
                        is_point_on_plane(p0, origin, normal, tol=tol)
                        and is_point_on_plane(pm, origin, normal, tol=tol)
                        and is_point_on_plane(p1, origin, normal, tol=tol)
                    ):
                        plane = cplane
                        break

        if plane is None:
            # Find a non-collinear vertex or curve midpoint on a candidate edge to define a plane
            v0 = seed.Vertexes[0].Point
            v1 = seed.Vertexes[-1].Point
            d0 = v1 - v0
            for cand in remaining:
                sample_pts = [vx.Point for vx in cand.Vertexes]
                sample_pts.append(cand.valueAt(0.5 * (cand.FirstParameter + cand.LastParameter)))
                for pt in sample_pts:
                    cross = d0.cross(pt - v0)
                    if cross.Length > VERTEX_TOL * max(d0.Length, 1.0):
                        plane = (v0, cross * (1.0 / cross.Length))
                        break
                if plane is not None:
                    break

        if plane is not None:
            origin, normal = plane
            kept: List[Any] = []
            for cand in remaining:
                p0 = cand.valueAt(cand.FirstParameter)
                pm = cand.valueAt(0.5 * (cand.FirstParameter + cand.LastParameter))
                p1 = cand.valueAt(cand.LastParameter)
                if (
                    is_point_on_plane(p0, origin, normal, tol=tol)
                    and is_point_on_plane(pm, origin, normal, tol=tol)
                    and is_point_on_plane(p1, origin, normal, tol=tol)
                ):
                    group.append(cand)
                else:
                    kept.append(cand)
            remaining = kept

        groups.append(group)
    return groups


def close_coplanar_loops(
    edges: Sequence[Any],
    existing_faces: Optional[Sequence[Any]] = None,
    tol: float = VERTEX_TOL,
) -> Tuple[List[Any], List[Any]]:
    """Auto-close closed coplanar loops of edges into valid Part.Face objects."""
    Part = _part()
    if not edges:
        return [], []

    existing_signatures = set()
    for ef in existing_faces or []:
        existing_signatures.add(
            (
                round(float(ef.Area), 4),
                round(float(ef.CenterOfMass.x), 3),
                round(float(ef.CenterOfMass.y), 3),
                round(float(ef.CenterOfMass.z), 3),
            )
        )

    created_faces: List[Any] = []
    loose_edges: List[Any] = []

    for group in _group_coplanar_edges(edges, tol=tol):
        split = _split_intersecting_edges(group, tol=tol)
        # Try sorting into edge loops
        try:
            edge_groups = Part.sortEdges(split)
        except Exception:
            edge_groups = [split]

        group_faces: List[Any] = []
        used_sigs = set()
        for eg in edge_groups:
            try:
                wire = Part.Wire(eg)
            except Exception:
                continue
            if not wire.isClosed():
                continue
            try:
                face = Part.Face(wire)
            except Exception:
                continue
            if not face.isValid() or float(face.Area) < MIN_FACE_AREA:
                continue
            fsig = (
                round(float(face.Area), 4),
                round(float(face.CenterOfMass.x), 3),
                round(float(face.CenterOfMass.y), 3),
                round(float(face.CenterOfMass.z), 3),
            )
            if fsig not in existing_signatures:
                group_faces.append(face)
                existing_signatures.add(fsig)
            for fe in face.Edges:
                used_sigs.add(_edge_signature(fe, tol=tol))

        unused = [e for e in split if _edge_signature(e, tol=tol) not in used_sigs]

        # If unused edges cross any newly created face, split that face too
        if group_faces and unused:
            refined_faces: List[Any] = []
            still_unused = list(unused)
            for gf in group_faces:
                sub_faces, rem = imprint_edges_on_face(gf, still_unused, tol=tol)
                refined_faces.extend(sub_faces)
                still_unused = rem
            created_faces.extend(refined_faces)
            loose_edges.extend(still_unused)
        else:
            created_faces.extend(group_faces)
            loose_edges.extend(unused)

    return created_faces, loose_edges


def imprint_edges_on_face(
    face: Any,
    edges: Sequence[Any],
    tol: float = VERTEX_TOL,
) -> Tuple[List[Any], List[Any]]:
    """Split a planar Part.Face with coplanar edges, returning (sub_faces, dangling_edges)."""
    Part = _part()
    if not is_planar_face(face):
        return [face], list(edges)

    coplanar = [e for e in edges if is_edge_on_face(e, face, tol=tol)]
    non_coplanar = [e for e in edges if e not in coplanar]
    if not coplanar:
        return [face], non_coplanar

    sub_faces: List[Any] = []
    dangling: List[Any] = []
    try:
        fused, map_list = face.generalFuse(coplanar, tol)
        mapped = map_list[0] if map_list else list(fused.Faces)
        sub_faces = _filter_valid_faces([s for s in mapped if isinstance(s, Part.Face)])
        if not sub_faces:
            sub_faces = _filter_valid_faces(list(fused.Faces))
        # Find any edges in fused that are not part of any face boundary
        dangling = _edges_in_faces(list(fused.Edges), sub_faces, tol=tol)
    except Exception:
        sub_faces = []

    # Fallback if generalFuse did not split a closed inner loop (e.g. circle strictly inside face)
    if len(sub_faces) <= 1 and coplanar:
        inner_faces, _ = close_coplanar_loops(coplanar, tol=tol)
        valid_inners = [
            inf
            for inf in inner_faces
            if float(inf.Area) < float(face.Area) - MIN_FACE_AREA
            and is_edge_on_face(inf.Edges[0], face, tol=tol)
        ]
        if valid_inners:
            try:
                outer = face
                for inf in valid_inners:
                    outer = outer.cut(inf)
                outer_faces = _filter_valid_faces(list(outer.Faces))
                parts = outer_faces + valid_inners
                fused2, _ = parts[0].generalFuse(parts[1:], tol)
                sub_faces2 = _filter_valid_faces(list(fused2.Faces))
                if len(sub_faces2) >= len(parts):
                    sub_faces = sub_faces2
                    dangling = _edges_in_faces(list(fused2.Edges), sub_faces, tol=tol)
            except Exception:
                pass

    if not sub_faces:
        return [face], list(edges)

    return sub_faces, non_coplanar + dangling


def _solid_imprint(
    solid: Any,
    edges: Sequence[Any],
    tol: float = VERTEX_TOL,
) -> Tuple[Any, List[Any]]:
    """Imprint coplanar edges onto planar faces of a closed solid while keeping it valid & closed."""
    Part = _part()
    matching = [
        e
        for e in edges
        if any(is_planar_face(f) and is_edge_on_face(e, f, tol=tol) for f in solid.Faces)
    ]
    if not matching:
        return solid, list(edges)

    unmatched = [e for e in edges if e not in matching]
    old_face_count = len(solid.Faces)
    new_solid = None

    try:
        fused, map_list = solid.generalFuse(matching, tol)
        solids = list(getattr(fused, "Solids", []))
        if len(solids) == 1 and solids[0].isValid() and solids[0].isClosed():
            if len(solids[0].Faces) > old_face_count:
                new_solid = solids[0]
            else:
                # Check if closed inner loop on a face needs explicit shell split
                new_solid = solids[0]
    except Exception:
        new_solid = None

    # Fallback: split affected face(s) individually and rebuild solid shell if needed
    if new_solid is None or len(new_solid.Faces) == old_face_count:
        rebuilt_faces: List[Any] = []
        any_split = False
        rem_edges = list(matching)
        for f in solid.Faces:
            sub_faces, rem_edges = imprint_edges_on_face(f, rem_edges, tol=tol)
            if len(sub_faces) > 1:
                any_split = True
            rebuilt_faces.extend(sub_faces)
        if any_split:
            try:
                fused_faces, _ = rebuilt_faces[0].generalFuse(rebuilt_faces[1:], tol)
                shell = Part.Shell(list(fused_faces.Faces))
                cand_solid = Part.Solid(shell)
                if cand_solid.isValid() and cand_solid.isClosed():
                    new_solid = cand_solid
            except Exception:
                pass

    if new_solid is None:
        return solid, list(edges)
    return new_solid, unmatched


def _standalone_elements(shape: Any, tol: float = VERTEX_TOL) -> Tuple[List[Any], List[Any], List[Any]]:
    """Split a Part.Shape into (solids, standalone_faces, loose_edges)."""
    solids = list(getattr(shape, "Solids", []))
    solid_face_sigs = set()
    for s in solids:
        for f in s.Faces:
            solid_face_sigs.add(
                (
                    round(float(f.Area), 4),
                    round(float(f.CenterOfMass.x), 3),
                    round(float(f.CenterOfMass.y), 3),
                    round(float(f.CenterOfMass.z), 3),
                )
            )

    all_faces = list(getattr(shape, "Faces", []))
    standalone_faces: List[Any] = []
    for f in all_faces:
        sig = (
            round(float(f.Area), 4),
            round(float(f.CenterOfMass.x), 3),
            round(float(f.CenterOfMass.y), 3),
            round(float(f.CenterOfMass.z), 3),
        )
        if sig not in solid_face_sigs:
            standalone_faces.append(f)

    loose_edges = _edges_in_faces(list(getattr(shape, "Edges", [])), all_faces, tol=tol)
    return solids, standalone_faces, loose_edges


def _assemble_shape(
    solids: Sequence[Any],
    faces: Sequence[Any],
    loose_edges: Sequence[Any],
) -> Any:
    Part = _part()
    items = list(solids) + list(faces) + list(loose_edges)
    if not items:
        return Part.Shape()
    if len(items) == 1:
        return items[0]
    return Part.Compound(items)


def imprint_edges_on_shape(
    host_shape: Any,
    new_edges: Sequence[Any],
    tol: float = VERTEX_TOL,
) -> ImprintResult:
    """Imprint new edges onto host_shape (face splitting + auto-loop closing)."""
    edges_in = list(new_edges)
    if not edges_in:
        if host_shape is None or host_shape.isNull():
            raise GeometryError("No edges provided to imprint")
        faces = list(host_shape.Faces)
        return ImprintResult(
            shape=host_shape,
            face_mapping={i: i for i in range(len(faces))},
            added_face_count=0,
            split_face_count=0,
            loose_edge_count=len(_edges_in_faces(list(host_shape.Edges), faces, tol=tol)),
        )

    if host_shape is None or host_shape.isNull():
        faces, loose = close_coplanar_loops(edges_in, tol=tol)
        result_shape = _assemble_shape([], faces, loose)
        return ImprintResult(
            shape=result_shape,
            face_mapping={},
            added_face_count=len(faces),
            split_face_count=0,
            loose_edge_count=len(loose),
        )

    old_faces = list(getattr(host_shape, "Faces", []))
    snapped_edges = snap_edges_to_shape(edges_in, host_shape, tol=tol)
    solids, standalone_faces, existing_loose = _standalone_elements(host_shape, tol=tol)

    remaining_edges = list(snapped_edges)
    updated_solids: List[Any] = []
    for sol in solids:
        new_sol, remaining_edges = _solid_imprint(sol, remaining_edges, tol=tol)
        updated_solids.append(new_sol)

    updated_faces: List[Any] = []
    for face in standalone_faces:
        sub_faces, remaining_edges = imprint_edges_on_face(face, remaining_edges, tol=tol)
        updated_faces.extend(sub_faces)

    # Combine existing loose edges + remaining new edges for auto-loop closing
    candidate_loose = existing_loose + remaining_edges
    new_loop_faces, final_loose = close_coplanar_loops(
        candidate_loose,
        existing_faces=[f for s in updated_solids for f in s.Faces] + updated_faces,
        tol=tol,
    )
    updated_faces.extend(new_loop_faces)

    result_shape = _assemble_shape(updated_solids, updated_faces, final_loose)
    new_faces = list(getattr(result_shape, "Faces", []))
    mapping = map_faces_by_geometry(old_faces, new_faces, tol=tol)

    counts_per_old: Dict[int, int] = {}
    for _, oi in mapping.items():
        counts_per_old[oi] = counts_per_old.get(oi, 0) + 1
    split_count = sum(1 for c in counts_per_old.values() if c > 1)

    return ImprintResult(
        shape=result_shape,
        face_mapping=mapping,
        added_face_count=max(0, len(new_faces) - len(old_faces)),
        split_face_count=split_count,
        loose_edge_count=len(final_loose),
    )


def offset_face_on_shape(
    host_shape: Any,
    face_index: int,
    distance: float,
    inward: bool = True,
    tol: float = VERTEX_TOL,
) -> ImprintResult:
    """RF-008: Offset a planar face inward (imprint) or outward (add outer border face)."""
    Part = _part()
    if host_shape is None or host_shape.isNull():
        raise GeometryError("Cannot offset on null shape")
    faces = list(getattr(host_shape, "Faces", []))
    if face_index < 0 or face_index >= len(faces):
        raise IndexError(f"Face index {face_index} out of range")

    target_face = faces[face_index]
    offset_wire = make_offset_wire(target_face, distance, inward=inward)

    if inward:
        return imprint_edges_on_shape(host_shape, list(offset_wire.Edges), tol=tol)

    # Outward offset: build outer ring around target_face and merge cleanly
    outer_disk = Part.Face(offset_wire)
    outer_ring = outer_disk.cut(target_face)
    ring_faces = _filter_valid_faces(list(outer_ring.Faces))
    if not ring_faces:
        raise GeometryError("Outward offset produced no valid outer ring face")

    old_faces = list(host_shape.Faces)
    try:
        fused, _ = host_shape.generalFuse(ring_faces, tol)
        result_shape = fused
    except Exception:
        result_shape = Part.Compound([host_shape] + ring_faces)

    new_faces = list(getattr(result_shape, "Faces", []))
    mapping = map_faces_by_geometry(old_faces, new_faces, tol=tol)
    return ImprintResult(
        shape=result_shape,
        face_mapping=mapping,
        added_face_count=max(0, len(new_faces) - len(old_faces)),
        split_face_count=0,
        loose_edge_count=len(_edges_in_faces(list(result_shape.Edges), new_faces, tol=tol)),
    )
