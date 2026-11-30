"""Inference snap catalog, colors, priorities, and axis lock enums (PRD Section 5.1-5.2)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional, Tuple

Vec3 = Tuple[float, float, float]


class SnapType(Enum):
    ENDPOINT = "Endpoint"
    INTERSECTION = "Intersection"
    MIDPOINT = "Midpoint"
    CENTER = "Center"
    QUADRANT = "Quadrant"
    GUIDE_POINT = "GuidePoint"
    ON_GUIDE = "OnGuide"
    ON_EDGE = "OnEdge"
    PARALLEL = "Parallel"
    PERPENDICULAR = "Perpendicular"
    TANGENT = "Tangent"
    BISECTOR = "Bisector"
    ON_FACE = "OnFace"
    FROM_POINT = "FromPoint"
    ON_AXIS_X = "OnAxisX"
    ON_AXIS_Y = "OnAxisY"
    ON_AXIS_Z = "OnAxisZ"
    SQUARE = "Square"
    GOLDEN_SECTION = "GoldenSection"
    HALF_CIRCLE = "HalfCircle"
    NONE = "None"


class AxisLock(Enum):
    NONE = "none"
    X = "x"
    Y = "y"
    Z = "z"
    PARALLEL = "parallel"
    PERPENDICULAR = "perpendicular"
    FACE_NORMAL = "face_normal"
    SHIFT_LINE = "shift_line"
    SHIFT_PLANE = "shift_plane"


def _hex_to_rgb01(hex_color: str) -> Tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
    )


@dataclass(frozen=True)
class SnapVisualSpec:
    snap_type: SnapType
    priority: int
    color_hex: str
    color_rgb: Tuple[float, float, float]
    marker_shape: str
    tooltip: str


def _spec(
    snap_type: SnapType,
    priority: int,
    color_hex: str,
    marker_shape: str,
    tooltip: str,
) -> SnapVisualSpec:
    return SnapVisualSpec(
        snap_type=snap_type,
        priority=priority,
        color_hex=color_hex,
        color_rgb=_hex_to_rgb01(color_hex),
        marker_shape=marker_shape,
        tooltip=tooltip,
    )


# Exact priority, hex color, and marker specification from PRD Section 5.1
SNAP_SPECS: Dict[SnapType, SnapVisualSpec] = {
    SnapType.ENDPOINT: _spec(SnapType.ENDPOINT, 1, "#2E7D32", "filled_circle", "Endpoint"),
    SnapType.INTERSECTION: _spec(SnapType.INTERSECTION, 2, "#111111", "cross_x", "Intersection"),
    SnapType.MIDPOINT: _spec(SnapType.MIDPOINT, 3, "#00ACC1", "hollow_circle", "Midpoint"),
    SnapType.CENTER: _spec(SnapType.CENTER, 4, "#558B2F", "target_circle", "Center"),
    SnapType.QUADRANT: _spec(SnapType.QUADRANT, 4, "#558B2F", "target_circle", "Quadrant"),
    SnapType.GUIDE_POINT: _spec(SnapType.GUIDE_POINT, 5, "#424242", "dashed_diamond", "Guide Point"),
    SnapType.ON_GUIDE: _spec(SnapType.ON_GUIDE, 5, "#424242", "dashed_diamond", "On Guide"),
    SnapType.ON_EDGE: _spec(SnapType.ON_EDGE, 6, "#E53935", "square", "On Edge"),
    SnapType.PARALLEL: _spec(SnapType.PARALLEL, 6, "#D81B60", "relational_line", "Parallel"),
    SnapType.PERPENDICULAR: _spec(SnapType.PERPENDICULAR, 6, "#D81B60", "relational_line", "Perpendicular"),
    SnapType.TANGENT: _spec(SnapType.TANGENT, 6, "#D81B60", "relational_line", "Tangent"),
    SnapType.BISECTOR: _spec(SnapType.BISECTOR, 6, "#D81B60", "relational_line", "Bisector"),
    SnapType.ON_FACE: _spec(SnapType.ON_FACE, 7, "#1E88E5", "diamond", "On Face"),
    SnapType.FROM_POINT: _spec(SnapType.FROM_POINT, 7, "#D81B60", "dotted_line", "From Point"),
    SnapType.ON_AXIS_X: _spec(SnapType.ON_AXIS_X, 8, "#E53935", "axis_line", "On Red Axis"),
    SnapType.ON_AXIS_Y: _spec(SnapType.ON_AXIS_Y, 8, "#43A047", "axis_line", "On Green Axis"),
    SnapType.ON_AXIS_Z: _spec(SnapType.ON_AXIS_Z, 8, "#1E88E5", "axis_line", "On Blue Axis"),
    SnapType.SQUARE: _spec(SnapType.SQUARE, 9, "#424242", "diagonal_dashed", "Square"),
    SnapType.GOLDEN_SECTION: _spec(SnapType.GOLDEN_SECTION, 9, "#424242", "diagonal_dashed", "Golden Section"),
    SnapType.HALF_CIRCLE: _spec(SnapType.HALF_CIRCLE, 9, "#00ACC1", "semicircle", "Half Circle"),
    SnapType.NONE: _spec(SnapType.NONE, 99, "#888888", "none", ""),
}


@dataclass
class SnapResult:
    snap_type: SnapType
    point: Vec3
    priority: int
    screen_distance: float
    world_distance: float
    direction: Optional[Vec3] = None
    normal: Optional[Vec3] = None
    entity_id: Optional[str] = None
    reference_point: Optional[Vec3] = None
    tooltip: str = ""
    color_hex: str = "#888888"
    locked: bool = False

    def __post_init__(self) -> None:
        spec = SNAP_SPECS.get(self.snap_type)
        if spec is not None:
            if not self.tooltip:
                self.tooltip = spec.tooltip
            if self.color_hex == "#888888":
                self.color_hex = spec.color_hex
