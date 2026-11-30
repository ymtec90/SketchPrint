"""Headless B-Rep edge healing and Eraser operations (RF-014, zero GUI imports)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from sketchprint.geometry.face_utils import (
    GeometryError,
    are_coplanar,
    get_face_plane,
    is_planar_face,
    map_faces_by_geometry,
)
from sketchprint.geometry.tolerances import COPLANAR_TOL, MIN_FACE_AREA, VERTEX_TOL


def _part() -> Any:
    import Part  # type: ignore

    return Part


@dataclass
class HealResult:
    shape: Any
    face_mapping: Dict[int, int]
    healed_faces_count: int
    removed_faces_count: int
    removed_edges_count: int


def _edge_sig(edge: Any, tol: float = VERTEX_TOL) -> Tuple[int, int, int, int]:
    c = edge.CenterOfMass
    s = 1.0 / max(tol, 1e-6)
    return (
        int(round(c.x * s)),
        int(round(c.y * s)),
        int(round(c.z * s)),
        int(round(edge.Length * s)),
    )


def _face_sig(face: Any) -> Tuple[int, int, int, int]:
    c = face.CenterOfMass
    return (
        int(round(float(face.Area) * 1000.0)),
        int(round(c.x * 1000.0)),
        int(round(c.y * 1000.0)),
        int(round(c.z * 1000.0)),
    )


def _assemble(items: List[Any]) -> Any:
    Part = _part()
    if not items:
        return Part.Shape()
    if len(items) == 1:
        return items[0]
    return Part.Compound(items)


def _heal_two_coplanar_faces(f1: Any, f2: Any, tol: float = VERTEX_TOL) -> Optional[Any]:
    """Merge two coplanar adjacent faces into a single clean planar face."""
    if not (is_planar_face(f1) and is_planar_face(f2)):
        return None
    o1, n1 = get_face_plane(f1)
    o2, n2 = get_face_plane(f2)
    if not are_coplanar(o1, n1, o2, n2, tol=COPLANAR_TOL):
        return None
    if n1.dot(n2) < 1.0 - COPLANAR_TOL:
        return None

    try:
        fused = f1.fuse(f2)
        cleaned = fused.removeSplitter()
        valid_faces = [
            f
            for f in cleaned.Faces
            if f.isValid() and float(f.Area) >= MIN_FACE_AREA
        ]
        if len(valid_faces) == 1:
            return valid_faces[0]
    except Exception:
        pass
    return None


def _erase_single_edge_sig(
    shape: Any,
    target_sig: Tuple[int, int, int, int],
    face_materials: Optional[Dict[str, str]],
    tol: float,
) -> Tuple[Any, int, int, bool]:
    """Erase one edge identified by signature; return (new_shape, healed_delta, removed_faces_delta, removed_flag)."""
    Part = _part()
    all_edges = list(getattr(shape, "Edges", []))
    target_edge = next((e for e in all_edges if _edge_sig(e, tol=tol) == target_sig), None)
    if target_edge is None:
        return shape, 0, 0, False

    solids = list(getattr(shape, "Solids", []))
    solid_face_sigs = {_face_sig(f) for s in solids for f in s.Faces}
    standalone_faces = [
        f for f in getattr(shape, "Faces", []) if _face_sig(f) not in solid_face_sigs
    ]
    all_face_edge_sigs = {
        _edge_sig(fe, tol=tol) for f in getattr(shape, "Faces", []) for fe in f.Edges
    }
    loose_edges = [
        e for e in all_edges if _edge_sig(e, tol=tol) not in all_face_edge_sigs
    ]

    # Case 1: Loose wireframe edge
    if target_sig not in all_face_edge_sigs:
        kept_loose = [e for e in loose_edges if _edge_sig(e, tol=tol) != target_sig]
        return _assemble(solids + standalone_faces + kept_loose), 0, 0, True

    # Find all faces referencing target_sig
    all_faces = list(getattr(shape, "Faces", []))
    adj_global_indices = [
        fi
        for fi, f in enumerate(all_faces)
        if any(_edge_sig(fe, tol=tol) == target_sig for fe in f.Edges)
    ]

    # Case 2: Edge belongs to a solid
    for si, sol in enumerate(solids):
        sol_adj_local = [
            li
            for li, f in enumerate(sol.Faces)
            if any(_edge_sig(fe, tol=tol) == target_sig for fe in f.Edges)
        ]
        if not sol_adj_local:
            continue

        if len(sol_adj_local) == 2:
            f1 = sol.Faces[sol_adj_local[0]]
            f2 = sol.Faces[sol_adj_local[1]]
            mat1 = (face_materials or {}).get(str(adj_global_indices[0])) if len(adj_global_indices) >= 2 else None
            mat2 = (face_materials or {}).get(str(adj_global_indices[1])) if len(adj_global_indices) >= 2 else None
            if mat1 == mat2:
                healed = _heal_two_coplanar_faces(f1, f2, tol=tol)
                if healed is not None:
                    new_face_list = [
                        f for li, f in enumerate(sol.Faces) if li not in sol_adj_local
                    ]
                    new_face_list.append(healed)
                    fused_faces, _ = new_face_list[0].generalFuse(new_face_list[1:], tol)
                    shell = Part.Shell(list(fused_faces.Faces))
                    new_sol = Part.Solid(shell)
                    if new_sol.isValid() and new_sol.isClosed():
                        final_solids = [
                            new_sol if idx == si else s for idx, s in enumerate(solids)
                        ]
                        return _assemble(final_solids + standalone_faces + loose_edges), 1, 0, True

        # Non-coplanar or unhealable solid edge: remove adjacent faces, keep remaining faces as shell/compound
        remaining_faces = [
            f for li, f in enumerate(sol.Faces) if li not in sol_adj_local
        ]
        other_solids = [s for idx, s in enumerate(solids) if idx != si]
        return (
            _assemble(other_solids + remaining_faces + standalone_faces + loose_edges),
            0,
            len(sol_adj_local),
            True,
        )

    # Case 3: Edge belongs to standalone faces
    st_adj = [
        fi
        for fi, f in enumerate(standalone_faces)
        if any(_edge_sig(fe, tol=tol) == target_sig for fe in f.Edges)
    ]
    if len(st_adj) == 2:
        f1 = standalone_faces[st_adj[0]]
        f2 = standalone_faces[st_adj[1]]
        mat1 = (face_materials or {}).get(str(adj_global_indices[0])) if len(adj_global_indices) >= 2 else None
        mat2 = (face_materials or {}).get(str(adj_global_indices[1])) if len(adj_global_indices) >= 2 else None
        if mat1 == mat2:
            healed = _heal_two_coplanar_faces(f1, f2, tol=tol)
            if healed is not None:
                rem = [f for fi, f in enumerate(standalone_faces) if fi not in st_adj]
                rem.append(healed)
                return _assemble(solids + rem + loose_edges), 1, 0, True

    rem = [f for fi, f in enumerate(standalone_faces) if fi not in st_adj]
    return _assemble(solids + rem + loose_edges), 0, len(st_adj), True


def erase_edges_on_shape(
    host_shape: Any,
    edge_indices: Sequence[int],
    face_materials: Optional[Dict[str, str]] = None,
    tol: float = VERTEX_TOL,
) -> HealResult:
    """RF-014: Erase edges and heal coplanar adjacent faces without orphan vertices."""
    if host_shape is None or host_shape.isNull():
        raise GeometryError("Cannot erase edges on empty shape")
    edges = list(getattr(host_shape, "Edges", []))
    if not edge_indices:
        faces = list(getattr(host_shape, "Faces", []))
        return HealResult(
            shape=host_shape,
            face_mapping={i: i for i in range(len(faces))},
            healed_faces_count=0,
            removed_faces_count=0,
            removed_edges_count=0,
        )

    target_sigs: List[Tuple[int, int, int, int]] = []
    seen: Set[Tuple[int, int, int, int]] = set()
    for ei in edge_indices:
        if ei < 0 or ei >= len(edges):
            raise IndexError(f"Edge index {ei} out of range (0..{len(edges) - 1})")
        sig = _edge_sig(edges[ei], tol=tol)
        if sig not in seen:
            seen.add(sig)
            target_sigs.append(sig)

    old_faces = list(getattr(host_shape, "Faces", []))
    current_shape = host_shape
    healed_total = 0
    removed_faces_total = 0
    removed_edges_total = 0

    for sig in target_sigs:
        current_shape, h_d, rf_d, removed = _erase_single_edge_sig(
            current_shape, sig, face_materials=face_materials, tol=tol
        )
        healed_total += h_d
        removed_faces_total += rf_d
        if removed:
            removed_edges_total += 1

    new_faces = list(getattr(current_shape, "Faces", []))
    mapping = map_faces_by_geometry(old_faces, new_faces, tol=tol)
    return HealResult(
        shape=current_shape,
        face_mapping=mapping,
        healed_faces_count=healed_total,
        removed_faces_count=removed_faces_total,
        removed_edges_count=removed_edges_total,
    )
