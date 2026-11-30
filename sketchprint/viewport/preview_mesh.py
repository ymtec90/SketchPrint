"""Temporary Coin3D wireframe, selection box, and ghost face previews."""

from __future__ import annotations

from typing import Any, Sequence, Tuple

from sketchprint.inference.snap_types import Vec3
from sketchprint.viewport.markers import _coin, hex_to_rgb


def build_wireframe_preview(
    segments: Sequence[Tuple[Vec3, Vec3]],
    color_hex: str = "#1E88E5",
    line_width: float = 2.0,
    dashed: bool = False,
) -> Any:
    """Build an SoSeparator containing multiple wireframe line segments."""
    coin = _coin()
    sep = coin.SoSeparator()

    col = coin.SoBaseColor()
    col.rgb.setValue(*hex_to_rgb(color_hex))
    sep.addChild(col)

    style = coin.SoDrawStyle()
    style.lineWidth = float(line_width)
    if dashed:
        style.linePattern = 0x0F0F
    sep.addChild(style)

    points = []
    counts = []
    for a, b in segments:
        points.append(a)
        points.append(b)
        counts.append(2)

    if points:
        coords = coin.SoCoordinate3()
        coords.point.setValues(0, len(points), points)
        sep.addChild(coords)

        lines = coin.SoLineSet()
        lines.numVertices.setValues(0, len(counts), counts)
        sep.addChild(lines)

    return sep


def build_selection_box_preview(
    corners_3d: Sequence[Vec3],
    crossing: bool,
) -> Any:
    """Build RF-001 selection box: solid blue (containment) or dashed green (crossing)."""
    if len(corners_3d) < 4:
        return build_wireframe_preview([], "#1E88E5")
    c0, c1, c2, c3 = corners_3d[0], corners_3d[1], corners_3d[2], corners_3d[3]
    segs = [(c0, c1), (c1, c2), (c2, c3), (c3, c0)]
    if crossing:
        return build_wireframe_preview(segs, color_hex="#2E7D32", line_width=2.0, dashed=True)
    return build_wireframe_preview(segs, color_hex="#1E88E5", line_width=2.0, dashed=False)


def build_ghost_face_preview(
    vertices_3d: Sequence[Vec3],
    color_hex: str = "#1E88E5",
    transparency: float = 0.65,
) -> Any:
    """Build a translucent Coin3D face preview."""
    coin = _coin()
    sep = coin.SoSeparator()

    mat = coin.SoMaterial()
    mat.diffuseColor.setValue(*hex_to_rgb(color_hex))
    mat.transparency.setValue(max(0.0, min(1.0, float(transparency))))
    sep.addChild(mat)

    if len(vertices_3d) >= 3:
        coords = coin.SoCoordinate3()
        coords.point.setValues(0, len(vertices_3d), list(vertices_3d))
        sep.addChild(coords)

        face = coin.SoFaceSet()
        face.numVertices.setValue(len(vertices_3d))
        sep.addChild(face)

    return sep
