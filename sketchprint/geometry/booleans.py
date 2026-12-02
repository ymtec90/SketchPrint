"""Headless B-Rep boolean operations with pre-flight manifold validation (RF-016)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict

from sketchprint.geometry.face_utils import GeometryError, map_faces_by_geometry
from sketchprint.geometry.manifold_check import NonManifoldError, check_solid_manifold
from sketchprint.geometry.tolerances import MIN_FACE_AREA, VERTEX_TOL


class BooleanOp(Enum):
    UNION = "union"
    SUBTRACT = "subtract"
    INTERSECT = "intersect"
    TRIM = "trim"


@dataclass
class BooleanResult:
    shape: Any
    operation: str
    face_mapping: Dict[int, int]
    kept_tool: bool


def execute_boolean(
    shape_a: Any,
    shape_b: Any,
    operation: str | BooleanOp,
    keep_tool: bool = False,
    tol: float = VERTEX_TOL,
    name_a: str = "Target",
    name_b: str = "Tool",
) -> BooleanResult:
    """Execute Union, Subtract, Intersect, or Trim after validating both solids are manifold."""
    op = BooleanOp(operation) if not isinstance(operation, BooleanOp) else operation

    rep_a = check_solid_manifold(shape_a, tol=tol)
    if not rep_a.is_manifold:
        raise NonManifoldError(
            f"{name_a} is not a closed manifold solid: {'; '.join(rep_a.issues)}",
            report=rep_a,
            object_name=name_a,
        )

    rep_b = check_solid_manifold(shape_b, tol=tol)
    if not rep_b.is_manifold:
        raise NonManifoldError(
            f"{name_b} is not a closed manifold solid: {'; '.join(rep_b.issues)}",
            report=rep_b,
            object_name=name_b,
        )

    old_faces = list(getattr(shape_a, "Faces", []))

    if op == BooleanOp.UNION:
        raw = shape_a.fuse(shape_b)
    elif op in (BooleanOp.SUBTRACT, BooleanOp.TRIM):
        raw = shape_a.cut(shape_b)
    elif op == BooleanOp.INTERSECT:
        raw = shape_a.common(shape_b)
    else:
        raise GeometryError(f"Unsupported boolean operation: {op}")

    if raw is None or raw.isNull():
        raise GeometryError(f"Boolean {op.value} produced null geometry")

    result_shape = raw
    try:
        cleaned = raw.removeSplitter()
        if cleaned.isValid() and float(cleaned.Volume) > MIN_FACE_AREA:
            result_shape = cleaned
    except Exception:
        pass

    if not result_shape.isValid():
        raise GeometryError(f"Boolean {op.value} produced invalid shape")

    solids = list(getattr(result_shape, "Solids", []))
    if not solids or float(result_shape.Volume) <= MIN_FACE_AREA:
        raise GeometryError(f"Boolean {op.value} produced empty volume")

    for s in solids:
        if not s.isClosed():
            raise GeometryError(f"Boolean {op.value} produced open shell")

    if len(solids) == 1:
        result_shape = solids[0]

    mapping = map_faces_by_geometry(old_faces, list(result_shape.Faces), tol=tol)
    return BooleanResult(
        shape=result_shape,
        operation=op.value,
        face_mapping=mapping,
        kept_tool=(keep_tool or op == BooleanOp.TRIM),
    )
