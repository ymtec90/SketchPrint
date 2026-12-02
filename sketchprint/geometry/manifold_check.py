"""Headless B-Rep manifold / watertight validator (RF-016, RF-023, zero GUI imports)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Sequence, Tuple

from sketchprint.geometry.face_utils import GeometryError
from sketchprint.geometry.tolerances import MIN_FACE_AREA, VERTEX_TOL


@dataclass
class ManifoldReport:
    is_manifold: bool
    is_valid: bool
    is_closed: bool
    solid_count: int
    open_edge_indices: List[int]
    open_edges: List[Any]
    issues: List[str]
    shell_count: int = 0


@dataclass
class ObjectManifoldResult:
    object_name: str
    object_label: str
    report: ManifoldReport


class NonManifoldError(GeometryError):
    """Raised when an operation requires manifold closed solids and finds defects."""

    def __init__(
        self,
        message: str,
        report: ManifoldReport,
        object_name: str = "",
    ) -> None:
        super().__init__(message)
        self.report = report
        self.object_name = object_name


def _edge_sig(edge: Any, tol: float = VERTEX_TOL) -> Tuple[int, int, int, int]:
    c = edge.CenterOfMass
    s = 1.0 / max(tol, 1e-6)
    return (
        int(round(c.x * s)),
        int(round(c.y * s)),
        int(round(c.z * s)),
        int(round(float(edge.Length) * s)),
    )


def check_solid_manifold(shape: Any, tol: float = VERTEX_TOL) -> ManifoldReport:
    """Validate that shape is a closed, valid, watertight manifold solid without naked edges."""
    if shape is None or shape.isNull():
        return ManifoldReport(
            is_manifold=False,
            is_valid=False,
            is_closed=False,
            solid_count=0,
            open_edge_indices=[],
            open_edges=[],
            issues=["Shape is null or empty"],
        )

    issues: List[str] = []
    is_valid = bool(shape.isValid())
    if not is_valid:
        issues.append("Shape failed OCCT isValid() check")

    solids = list(getattr(shape, "Solids", []))
    solid_count = len(solids)
    shells = list(getattr(shape, "Shells", []))
    shell_count = len(shells)
    faces = list(getattr(shape, "Faces", []))
    edges = list(getattr(shape, "Edges", []))

    if solid_count == 0:
        issues.append("Shape contains no closed solid (open shell or 2D face)")

    all_solids_closed = solid_count >= 1
    for si, sol in enumerate(solids):
        if not sol.isClosed():
            all_solids_closed = False
            issues.append(f"Solid #{si + 1} is not closed")
        if float(sol.Volume) <= MIN_FACE_AREA:
            all_solids_closed = False
            issues.append(f"Solid #{si + 1} has zero or negative volume")

    # Count edge incidences across all faces (seam edges on closed periodic surfaces count as 2)
    sig_counts: Dict[Tuple[int, int, int, int], int] = {}
    for f in faces:
        for fe in getattr(f, "Edges", []):
            is_degen = False
            if hasattr(fe, "isDegenerated"):
                try:
                    is_degen = bool(fe.isDegenerated())
                except Exception:
                    is_degen = False
            if is_degen or float(getattr(fe, "Length", 0.0)) <= 1e-7:
                continue
            sig = _edge_sig(fe, tol=tol)
            is_seam = False
            if hasattr(fe, "isSeam"):
                try:
                    is_seam = bool(fe.isSeam(f))
                except Exception:
                    is_seam = False
            sig_counts[sig] = sig_counts.get(sig, 0) + (2 if is_seam else 1)

    open_edge_indices: List[int] = []
    open_edges: List[Any] = []
    for ei, edge in enumerate(edges):
        is_degen = False
        if hasattr(edge, "isDegenerated"):
            try:
                is_degen = bool(edge.isDegenerated())
            except Exception:
                is_degen = False
        if is_degen or float(getattr(edge, "Length", 0.0)) <= 1e-7:
            continue
        sig = _edge_sig(edge, tol=tol)
        cnt = sig_counts.get(sig, 0)
        if cnt != 2:
            open_edge_indices.append(ei)
            open_edges.append(edge)

    if open_edges:
        issues.append(f"Detected {len(open_edges)} open/non-manifold edge(s)")

    is_closed = bool(shape.isClosed()) and all_solids_closed
    is_manifold = bool(is_valid and is_closed and solid_count >= 1 and len(open_edges) == 0)

    return ManifoldReport(
        is_manifold=is_manifold,
        is_valid=is_valid,
        is_closed=is_closed,
        solid_count=solid_count,
        open_edge_indices=open_edge_indices,
        open_edges=open_edges,
        issues=issues,
        shell_count=shell_count,
    )


def extract_object_shape(obj: Any) -> Any:
    """Extract world-space Part.Shape from Solid, Group, ComponentInstance, or Part::Feature."""
    if obj is None:
        return None
    stype = getattr(obj, "SketchPrintType", None)
    if stype == "Group":
        from sketchprint.objects.group_proxy import get_group_shape

        return get_group_shape(obj)
    if stype == "ComponentInstance" or getattr(obj, "TypeId", "") == "App::Link":
        from sketchprint.objects.component_proxy import get_component_instance_shape

        return get_component_instance_shape(obj)
    shape = getattr(obj, "Shape", None)
    if shape is not None and not shape.isNull():
        return shape
    return None


def validate_objects_manifold(
    objects: Sequence[Any],
    tol: float = VERTEX_TOL,
) -> List[ObjectManifoldResult]:
    """Run check_solid_manifold across multiple document objects (Solids, Groups, Components)."""
    results: List[ObjectManifoldResult] = []
    for obj in objects:
        if obj is None:
            continue
        shape = extract_object_shape(obj)
        report = check_solid_manifold(shape, tol=tol)
        results.append(
            ObjectManifoldResult(
                object_name=str(getattr(obj, "Name", "")),
                object_label=str(getattr(obj, "Label", getattr(obj, "Name", "Object"))),
                report=report,
            )
        )
    return results
