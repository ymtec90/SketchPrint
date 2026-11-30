"""Geometric and inference tolerances for SketchPrint (headless, zero GUI imports)."""

from __future__ import annotations

# RNF-002 geometric tolerances (base unit: millimeters)
VERTEX_TOL: float = 1e-4
COPLANAR_TOL: float = 1e-5
ANGLE_TOL_RAD: float = 1e-5
MIN_FACE_AREA: float = 1e-6
MAX_SHAPE_TOL: float = 1e-2

# Push/Pull through-cut mitigation (PRD Section 10)
THROUGH_CUT_OVERSIZE: float = 0.05

# Inference and proportion constants (PRD Section 5)
SNAP_SCREEN_RADIUS_PX: float = 12.0
FROM_POINT_DWELL_MS: float = 300.0
GOLDEN_RATIO: float = (1.0 + 5.0 ** 0.5) / 2.0
