"""Headless B-Rep Push/Pull operations (RF-009: fuse, cut, through-hole, Ctrl new face)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from sketchprint.geometry.face_utils import (
    GeometryError,
    NonPlanarFaceError,
    find_opposite_parallel_face,
    get_face_plane,
    get_outward_face_normal,
    is_planar_face,
    map_faces_by_geometry,
)
from sketchprint.geometry.imprinting import imprint_edges_on_shape
from sketchprint.geometry.tolerances import (
    MIN_FACE_AREA,
    THROUGH_CUT_OVERSIZE,
    VERTEX_TOL,
)


def _part() -> Any:
    import Part  # type: ignore

    return Part


@dataclass
class PushPullResult:
    shape: Any
    face_mapping: Dict[int, int]
    operation: str
    through_hole: bool
    distance: float


def _face_sig(face: Any) -> Tuple[int, int, int, int]:
    c = face.CenterOfMass
    return (
        int(round(float(face.Area) * 1000.0)),
        int(round(float(c.x) * 1000.0)),
        int(round(float(c.y) * 1000.0)),
        int(round(float(c.z) * 1000.0)),
    )


def _find_owner_solid(host_shape: Any, target_face: Any) -> Tuple[Optional[int], List[Any]]:
    solids = list(getattr(host_shape, "Solids", []))
    t_sig = _face_sig(target_face)
    for si, sol in enumerate(solids):
        for f in sol.Faces:
            if _face_sig(f) == t_sig:
                return si, solids
    return None, solids


def _standalone_parts(host_shape: Any, solids: List[Any], exclude_face_sig: Optional[Tuple[int, int, int, int]] = None) -> List[Any]:
    solid_sigs = {_face_sig(f) for s in solids for f in s.Faces}
    items: List[Any] = []
    for f in getattr(host_shape, "Faces", []):
        sig = _face_sig(f)
        if sig in solid_sigs:
            continue
        if exclude_face_sig is not None and sig == exclude_face_sig:
            continue
        items.append(f)

    face_edge_sigs = {
        (
            int(round(float(e.Length) * 1000.0)),
            int(round(float(e.CenterOfMass.x) * 1000.0)),
            int(round(float(e.CenterOfMass.y) * 1000.0)),
            int(round(float(e.CenterOfMass.z) * 1000.0)),
        )
        for f in getattr(host_shape, "Faces", [])
        for e in f.Edges
    }
    for e in getattr(host_shape, "Edges", []):
        esig = (
            int(round(float(e.Length) * 1000.0)),
            int(round(float(e.CenterOfMass.x) * 1000.0)),
            int(round(float(e.CenterOfMass.y) * 1000.0)),
            int(round(float(e.CenterOfMass.z) * 1000.0)),
        )
        if esig not in face_edge_sigs:
            items.append(e)
    return items


def _assemble(items: List[Any]) -> Any:
    Part = _part()
    if not items:
        return Part.Shape()
    if len(items) == 1:
        return items[0]
    return Part.Compound(items)


def _valid_single_solid(shape: Any) -> Any:
    solids = list(getattr(shape, "Solids", []))
    if len(solids) == 1:
        sol = solids[0]
    elif isinstance(shape, _part().Solid):
        sol = shape
    else:
        raise GeometryError("Push/Pull did not produce a single valid solid")
    if not sol.isValid() or not sol.isClosed() or float(sol.Volume) <= MIN_FACE_AREA:
        raise GeometryError("Push/Pull produced an invalid or open solid")
    return sol


def execute_push_pull(
    host_shape: Any,
    face_index: int,
    distance: float,
    create_new_face: bool = False,
    face_materials: Optional[Dict[str, str]] = None,
    tol: float = VERTEX_TOL,
) -> PushPullResult:
    """Execute direct B-Rep Push/Pull (extrude/fuse/cut/through-hole) on a planar face."""
    del face_materials  # Material remapping is driven by returned face_mapping
    if host_shape is None or host_shape.isNull():
        raise GeometryError("Cannot Push/Pull on empty shape")

    faces = list(getattr(host_shape, "Faces", []))
    if face_index < 0 or face_index >= len(faces):
        raise IndexError(f"Face index {face_index} out of range (0..{len(faces) - 1})")

    d = float(distance)
    if abs(d) <= VERTEX_TOL:
        raise GeometryError(f"Push/Pull distance must be > {VERTEX_TOL} mm")

    target_face = faces[face_index]
    if not is_planar_face(target_face):
        raise NonPlanarFaceError("Push/Pull em faces curvas previsto para v2.1")

    old_faces = list(faces)
    owner_idx, solids = _find_owner_solid(host_shape, target_face)

    # Case 1: Standalone planar face -> extrude directly into a new solid
    if owner_idx is None:
        _, normal = get_face_plane(target_face)
        new_solid = _valid_single_solid(target_face.extrude(normal * d))
        other_items = list(solids) + _standalone_parts(
            host_shape, solids, exclude_face_sig=_face_sig(target_face)
        )
        result_shape = _assemble([new_solid] + other_items)
        new_faces = list(result_shape.Faces)
        mapping = map_faces_by_geometry(old_faces, new_faces, tol=tol)
        for ni in range(len(new_faces)):
            if ni not in mapping:
                mapping[ni] = face_index
        return PushPullResult(
            shape=result_shape,
            face_mapping=mapping,
            operation="extrude",
            through_hole=False,
            distance=d,
        )

    # Case 2: Face belongs to a closed solid
    parent_solid = solids[owner_idx]
    out_n = get_outward_face_normal(target_face, parent_solid)
    local_face_idx = next(
        i for i, f in enumerate(parent_solid.Faces) if _face_sig(f) == _face_sig(target_face)
    )
    through_hole = False

    if d > 0.0:
        operation = "fuse"
        prism = target_face.extrude(out_n * d)
        fused = parent_solid.fuse(prism)
        if not create_new_face:
            try:
                cleaned = fused.removeSplitter()
                if cleaned.isValid() and cleaned.isClosed():
                    fused = cleaned
            except Exception:
                pass
            updated_solid = _valid_single_solid(fused)
        else:
            # Preserve dividing perimeter seam (Ctrl = create_new_face)
            updated_solid = _valid_single_solid(fused)
            base_edges = list(target_face.OuterWire.Edges)
            imp = imprint_edges_on_shape(updated_solid, base_edges, tol=tol)
            updated_solid = _valid_single_solid(imp.shape)
    else:
        depth = abs(d)
        opp = find_opposite_parallel_face(parent_solid, local_face_idx)
        oversize = THROUGH_CUT_OVERSIZE
        entry_face = target_face.copy()
        entry_face.translate(out_n * oversize)

        if opp is not None and depth >= opp[1] - max(oversize, 1e-2):
            through_hole = True
            operation = "through_hole"
            cut_depth = opp[1] if depth <= opp[1] + oversize else depth
            cut_prism = entry_face.extrude(out_n * (-(cut_depth + 2.0 * oversize)))
        else:
            operation = "cut"
            cut_prism = entry_face.extrude(out_n * (-(depth + oversize)))

        raw_cut = parent_solid.cut(cut_prism)
        try:
            cleaned = raw_cut.removeSplitter()
            if cleaned.isValid() and cleaned.isClosed():
                raw_cut = cleaned
        except Exception:
            pass
        updated_solid = _valid_single_solid(raw_cut)

    final_solids = [
        updated_solid if si == owner_idx else s for si, s in enumerate(solids)
    ]
    result_shape = _assemble(final_solids + _standalone_parts(host_shape, solids))
    new_faces = list(result_shape.Faces)
    mapping = map_faces_by_geometry(old_faces, new_faces, tol=tol)
    for ni in range(len(new_faces)):
        if ni not in mapping:
            mapping[ni] = face_index

    return PushPullResult(
        shape=result_shape,
        face_mapping=mapping,
        operation=operation,
        through_hole=through_hole,
        distance=d,
    )
