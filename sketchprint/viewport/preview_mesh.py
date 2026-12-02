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


def build_protractor_gizmo(
    pivot: Vec3,
    normal: Vec3,
    radius: float = 20.0,
    color_hex: str = "#1E88E5",
) -> Any:
    """RF-011: Build a Coin3D circular protractor ring oriented to (pivot, normal)."""
    import math

    px, py, pz = pivot
    nx, ny, nz = normal
    nlen = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    nx, ny, nz = nx / nlen, ny / nlen, nz / nlen

    rx, ry, rz = (1.0, 0.0, 0.0) if abs(nx) < 0.9 else (0.0, 1.0, 0.0)
    ux = ny * rz - nz * ry
    uy = nz * rx - nx * rz
    uz = nx * ry - ny * rx
    ulen = math.sqrt(ux * ux + uy * uy + uz * uz) or 1.0
    ux, uy, uz = ux / ulen, uy / ulen, uz / ulen

    vx = ny * uz - nz * uy
    vy = nz * ux - nx * uz
    vz = nx * uy - ny * ux

    segs = []
    n_seg = 36
    pts = []
    for k in range(n_seg):
        ang = 2.0 * math.pi * k / n_seg
        ca, sa = math.cos(ang), math.sin(ang)
        pts.append((
            px + radius * (ux * ca + vx * sa),
            py + radius * (uy * ca + vy * sa),
            pz + radius * (uz * ca + vz * sa),
        ))
    for k in range(n_seg):
        segs.append((pts[k], pts[(k + 1) % n_seg]))
    # Tick marks every 15 degrees (24 ticks)
    for k in range(24):
        ang = 2.0 * math.pi * k / 24
        ca, sa = math.cos(ang), math.sin(ang)
        r_in = radius * (0.82 if k % 6 == 0 else 0.9)
        p_in = (
            px + r_in * (ux * ca + vx * sa),
            py + r_in * (uy * ca + vy * sa),
            pz + r_in * (uz * ca + vz * sa),
        )
        p_out = (
            px + radius * (ux * ca + vx * sa),
            py + radius * (uy * ca + vy * sa),
            pz + radius * (uz * ca + vz * sa),
        )
        segs.append((p_in, p_out))
    return build_wireframe_preview(segs, color_hex=color_hex, line_width=2.0)


def build_scale_box_gizmo(
    handles: Sequence[Any],
    bbox_min: Vec3,
    bbox_max: Vec3,
    active_handle_idx: int | None = None,
    handle_size: float = 2.0,
) -> Any:
    """RF-012: Build yellow bounding box + 26 handle cubes in Coin3D."""
    coin = _coin()
    sep = coin.SoSeparator()

    x0, y0, z0 = bbox_min
    x1, y1, z1 = bbox_max
    box_segs = [
        ((x0, y0, z0), (x1, y0, z0)), ((x1, y0, z0), (x1, y1, z0)),
        ((x1, y1, z0), (x0, y1, z0)), ((x0, y1, z0), (x0, y0, z0)),
        ((x0, y0, z1), (x1, y0, z1)), ((x1, y0, z1), (x1, y1, z1)),
        ((x1, y1, z1), (x0, y1, z1)), ((x0, y1, z1), (x0, y0, z1)),
        ((x0, y0, z0), (x0, y0, z1)), ((x1, y0, z0), (x1, y0, z1)),
        ((x1, y1, z0), (x1, y1, z1)), ((x0, y1, z0), (x0, y1, z1)),
    ]
    sep.addChild(build_wireframe_preview(box_segs, color_hex="#FBC02D", line_width=1.5))

    for h in handles:
        h_sep = coin.SoSeparator()
        tr = coin.SoTranslation()
        tr.translation.setValue(*h.position)
        h_sep.addChild(tr)

        col = coin.SoBaseColor()
        rgb = hex_to_rgb("#2E7D32" if h.index == active_handle_idx else "#558B2F")
        col.rgb.setValue(*rgb)
        h_sep.addChild(col)

        cube = coin.SoCube()
        cube.width = float(handle_size)
        cube.height = float(handle_size)
        cube.depth = float(handle_size)
        h_sep.addChild(cube)
        sep.addChild(h_sep)

    return sep
