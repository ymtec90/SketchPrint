"""Coin3D screen-space snap markers, inference lines, and viewport tooltips."""

from __future__ import annotations

import math
from typing import Any, List, Tuple

from sketchprint.inference.snap_types import SNAP_SPECS, SnapResult, SnapType, Vec3


def _coin() -> Any:
    from pivy import coin  # type: ignore

    if hasattr(coin.SoDB, "isInitialized") and not coin.SoDB.isInitialized():
        coin.SoDB.init()
    return coin


def hex_to_rgb(hex_color: str) -> Tuple[float, float, float]:
    """Convert '#RRGGBB' hex string to normalized (r, g, b) floats in [0.0, 1.0]."""
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return (0.5, 0.5, 0.5)
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
    )


def _polyline_node(coin: Any, points: List[Vec3], color_rgb: Tuple[float, float, float], width: float = 2.0, dashed: bool = False) -> Any:
    sep = coin.SoSeparator()
    col = coin.SoBaseColor()
    col.rgb.setValue(*color_rgb)
    sep.addChild(col)

    draw_style = coin.SoDrawStyle()
    draw_style.lineWidth = float(width)
    if dashed:
        draw_style.linePattern = 0x0F0F
    sep.addChild(draw_style)

    coords = coin.SoCoordinate3()
    coords.point.setValues(0, len(points), points)
    sep.addChild(coords)

    line = coin.SoLineSet()
    line.numVertices.setValue(len(points))
    sep.addChild(line)
    return sep


def _filled_polygon_node(coin: Any, points: List[Vec3], color_rgb: Tuple[float, float, float]) -> Any:
    sep = coin.SoSeparator()
    col = coin.SoBaseColor()
    col.rgb.setValue(*color_rgb)
    sep.addChild(col)

    coords = coin.SoCoordinate3()
    coords.point.setValues(0, len(points), points)
    sep.addChild(coords)

    face = coin.SoFaceSet()
    face.numVertices.setValue(len(points))
    sep.addChild(face)
    return sep


def _circle_points(radius: float, segments: int = 16) -> List[Vec3]:
    pts: List[Vec3] = []
    for i in range(segments + 1):
        ang = 2.0 * math.pi * (i % segments) / segments
        pts.append((radius * math.cos(ang), radius * math.sin(ang), 0.0))
    return pts


def build_snap_marker(snap: SnapResult, scale: float = 1.0) -> Any:
    """Build a Coin3D SoSeparator representing the visual snap marker from PRD 5.1."""
    coin = _coin()
    spec = SNAP_SPECS.get(snap.snap_type, SNAP_SPECS[SnapType.NONE])
    rgb = hex_to_rgb(snap.color_hex or spec.color_hex)

    root = coin.SoSeparator()
    trans = coin.SoTranslation()
    trans.translation.setValue(*snap.point)
    root.addChild(trans)

    r = 1.5 * float(scale)
    shape = spec.marker_shape

    if shape == "filled_circle":
        root.addChild(_filled_polygon_node(coin, _circle_points(r, 16)[:-1], rgb))
    elif shape == "cross_x":
        # Contrast halo behind black cross
        halo_rgb = (1.0, 1.0, 1.0)
        root.addChild(_polyline_node(coin, [(-r, -r, 0.0), (r, r, 0.0)], halo_rgb, width=4.0))
        root.addChild(_polyline_node(coin, [(-r, r, 0.0), (r, -r, 0.0)], halo_rgb, width=4.0))
        root.addChild(_polyline_node(coin, [(-r, -r, 0.0), (r, r, 0.0)], rgb, width=2.0))
        root.addChild(_polyline_node(coin, [(-r, r, 0.0), (r, -r, 0.0)], rgb, width=2.0))
    elif shape == "hollow_circle":
        root.addChild(_polyline_node(coin, _circle_points(r, 18), rgb, width=2.5))
    elif shape == "target_circle":
        root.addChild(_polyline_node(coin, _circle_points(r * 1.1, 18), rgb, width=2.0))
        root.addChild(_filled_polygon_node(coin, _circle_points(r * 0.4, 12)[:-1], rgb))
    elif shape == "dashed_diamond":
        pts = [(0.0, r, 0.0), (r, 0.0, 0.0), (0.0, -r, 0.0), (-r, 0.0, 0.0), (0.0, r, 0.0)]
        root.addChild(_polyline_node(coin, pts, rgb, width=2.0, dashed=True))
    elif shape == "square":
        pts = [(-r, -r, 0.0), (r, -r, 0.0), (r, r, 0.0), (-r, r, 0.0), (-r, -r, 0.0)]
        root.addChild(_polyline_node(coin, pts, rgb, width=2.0))
    else:
        # diamond / default
        pts = [(0.0, r, 0.0), (r, 0.0, 0.0), (0.0, -r, 0.0), (-r, 0.0, 0.0), (0.0, r, 0.0)]
        root.addChild(_polyline_node(coin, pts, rgb, width=2.0))

    return root


def build_inference_line(
    start: Vec3,
    end: Vec3,
    color_hex: str,
    dashed: bool = False,
    line_width: float = 2.0,
) -> Any:
    """Build a Coin3D line segment between two 3D points with inference color."""
    coin = _coin()
    return _polyline_node(coin, [start, end], hex_to_rgb(color_hex), width=line_width, dashed=dashed)


def build_tooltip_node(point: Vec3, text: str, color_hex: str = "#222222") -> Any:
    """Build a crisp Coin3D screen-space text tooltip anchored near a 3D point."""
    coin = _coin()
    sep = coin.SoSeparator()

    trans = coin.SoTranslation()
    trans.translation.setValue(point[0], point[1], point[2])
    sep.addChild(trans)

    col = coin.SoBaseColor()
    col.rgb.setValue(*hex_to_rgb(color_hex))
    sep.addChild(col)

    txt = coin.SoText2()
    txt.string.setValue(str(text))
    sep.addChild(txt)
    return sep
