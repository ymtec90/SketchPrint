"""Cached 3D spatial hash grid for fast inference queries (RNF-001, zero GUI imports)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from sketchprint.inference.raycaster import (
    CameraRay,
    any_perpendicular,
    ray_aabb_intersects,
    to_vec3,
    vec_add,
    vec_cross,
    vec_norm,
    vec_scale,
)
from sketchprint.inference.snap_types import Vec3

GridCell = Tuple[int, int, int]


@dataclass(frozen=True)
class IndexedVertex:
    idx: int
    point: Vec3
    entity_id: str


@dataclass(frozen=True)
class IndexedEdge:
    idx: int
    start: Vec3
    end: Vec3
    midpoint: Vec3
    entity_id: str
    bbox_min: Vec3
    bbox_max: Vec3
    is_circle: bool = False
    center: Optional[Vec3] = None
    normal: Optional[Vec3] = None
    radius: Optional[float] = None


@dataclass(frozen=True)
class IndexedFace:
    idx: int
    origin: Vec3
    normal: Vec3
    bbox_min: Vec3
    bbox_max: Vec3
    entity_id: str
    polygon: Optional[Tuple[Vec3, ...]] = None
    part_face: Any = None


@dataclass(frozen=True)
class IndexedGuide:
    idx: int
    origin: Vec3
    direction: Optional[Vec3]  # None for GuidePoint, unit vector for GuideLine
    entity_id: str


@dataclass
class SpatialCandidates:
    vertices: List[IndexedVertex]
    midpoints: List[IndexedEdge]
    centers: List[Tuple[Vec3, str]]
    quadrants: List[Tuple[Vec3, str]]
    edges: List[IndexedEdge]
    faces: List[IndexedFace]
    guide_points: List[IndexedGuide]
    guide_lines: List[IndexedGuide]


class SpatialIndex:
    """Spatial hash grid indexing vertices, edges, circles, faces, and construction guides."""

    def __init__(self, cell_size: float = 25.0) -> None:
        self.cell_size = max(1.0, float(cell_size))
        self._version: int = 0
        self.clear()

    @property
    def version(self) -> int:
        return self._version

    def invalidate(self) -> None:
        self._version += 1

    def clear(self) -> None:
        self.vertices: List[IndexedVertex] = []
        self.edges: List[IndexedEdge] = []
        self.faces: List[IndexedFace] = []
        self.centers: List[Tuple[Vec3, str]] = []
        self.quadrants: List[Tuple[Vec3, str]] = []
        self.guide_points: List[IndexedGuide] = []
        self.guide_lines: List[IndexedGuide] = []

        self._vertex_cells: Dict[GridCell, List[int]] = {}
        self._midpoint_cells: Dict[GridCell, List[int]] = {}
        self._center_cells: Dict[GridCell, List[int]] = {}
        self._quadrant_cells: Dict[GridCell, List[int]] = {}
        self._guide_pt_cells: Dict[GridCell, List[int]] = {}
        self._edge_cells: Dict[GridCell, List[int]] = {}
        self._face_cells: Dict[GridCell, List[int]] = {}
        self._large_edges: List[int] = []
        self._large_faces: List[int] = []

        self._global_min: Optional[List[float]] = None
        self._global_max: Optional[List[float]] = None
        self._version += 1

    def _cell_for(self, pt: Vec3) -> GridCell:
        cs = self.cell_size
        return (
            math.floor(pt[0] / cs),
            math.floor(pt[1] / cs),
            math.floor(pt[2] / cs),
        )

    def _expand_global_bounds(self, pmin: Vec3, pmax: Vec3) -> None:
        if self._global_min is None or self._global_max is None:
            self._global_min = [pmin[0], pmin[1], pmin[2]]
            self._global_max = [pmax[0], pmax[1], pmax[2]]
        else:
            for i in range(3):
                self._global_min[i] = min(self._global_min[i], pmin[i])
                self._global_max[i] = max(self._global_max[i], pmax[i])

    def _cells_for_aabb(self, bmin: Vec3, bmax: Vec3) -> Optional[List[GridCell]]:
        cmin = self._cell_for(bmin)
        cmax = self._cell_for(bmax)
        nx = cmax[0] - cmin[0] + 1
        ny = cmax[1] - cmin[1] + 1
        nz = cmax[2] - cmin[2] + 1
        if nx * ny * nz > 256:
            return None
        cells = []
        for ix in range(cmin[0], cmax[0] + 1):
            for iy in range(cmin[1], cmax[1] + 1):
                for iz in range(cmin[2], cmax[2] + 1):
                    cells.append((ix, iy, iz))
        return cells

    def add_vertex(self, point: Any, entity_id: str = "") -> int:
        pt = to_vec3(point)
        idx = len(self.vertices)
        self.vertices.append(IndexedVertex(idx=idx, point=pt, entity_id=entity_id))
        self._vertex_cells.setdefault(self._cell_for(pt), []).append(idx)
        self._expand_global_bounds(pt, pt)
        return idx

    def add_circle(
        self,
        center: Any,
        normal: Any,
        radius: float,
        entity_id: str = "",
    ) -> None:
        c = to_vec3(center)
        n = vec_norm(to_vec3(normal))
        r = float(radius)
        c_idx = len(self.centers)
        self.centers.append((c, entity_id))
        self._center_cells.setdefault(self._cell_for(c), []).append(c_idx)
        self._expand_global_bounds(c, c)

        u = any_perpendicular(n)
        v = vec_cross(n, u)
        for q_dir in (u, vec_scale(u, -1.0), v, vec_scale(v, -1.0)):
            qp = vec_add(c, vec_scale(q_dir, r))
            q_idx = len(self.quadrants)
            self.quadrants.append((qp, entity_id))
            self._quadrant_cells.setdefault(self._cell_for(qp), []).append(q_idx)
            self._expand_global_bounds(qp, qp)

    def add_edge(
        self,
        start: Any,
        end: Any,
        entity_id: str = "",
        is_circle: bool = False,
        center: Any = None,
        normal: Any = None,
        radius: Optional[float] = None,
    ) -> int:
        a = to_vec3(start)
        b = to_vec3(end)
        mid = ((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5, (a[2] + b[2]) * 0.5)
        c_pt = to_vec3(center) if center is not None else None
        n_vec = vec_norm(to_vec3(normal)) if normal is not None else None

        if is_circle and c_pt is not None and radius is not None:
            r = float(radius)
            bmin = (c_pt[0] - r, c_pt[1] - r, c_pt[2] - r)
            bmax = (c_pt[0] + r, c_pt[1] + r, c_pt[2] + r)
            self.add_circle(c_pt, n_vec or (0.0, 0.0, 1.0), r, entity_id=entity_id)
        else:
            bmin = (min(a[0], b[0]), min(a[1], b[1]), min(a[2], b[2]))
            bmax = (max(a[0], b[0]), max(a[1], b[1]), max(a[2], b[2]))

        idx = len(self.edges)
        edge = IndexedEdge(
            idx=idx,
            start=a,
            end=b,
            midpoint=mid,
            entity_id=entity_id,
            bbox_min=bmin,
            bbox_max=bmax,
            is_circle=is_circle,
            center=c_pt,
            normal=n_vec,
            radius=radius,
        )
        self.edges.append(edge)
        self._expand_global_bounds(bmin, bmax)

        if not is_circle:
            self._midpoint_cells.setdefault(self._cell_for(mid), []).append(idx)

        cells = self._cells_for_aabb(bmin, bmax)
        if cells is None:
            self._large_edges.append(idx)
        else:
            for cell in cells:
                self._edge_cells.setdefault(cell, []).append(idx)
        return idx

    def add_face(
        self,
        origin: Any,
        normal: Any,
        bbox_min: Any,
        bbox_max: Any,
        entity_id: str = "",
        polygon: Optional[Sequence[Any]] = None,
        part_face: Any = None,
    ) -> int:
        orig = to_vec3(origin)
        n = vec_norm(to_vec3(normal))
        bmin = to_vec3(bbox_min)
        bmax = to_vec3(bbox_max)
        poly = tuple(to_vec3(p) for p in polygon) if polygon is not None else None

        idx = len(self.faces)
        face = IndexedFace(
            idx=idx,
            origin=orig,
            normal=n,
            bbox_min=bmin,
            bbox_max=bmax,
            entity_id=entity_id,
            polygon=poly,
            part_face=part_face,
        )
        self.faces.append(face)
        self._expand_global_bounds(bmin, bmax)

        cells = self._cells_for_aabb(bmin, bmax)
        if cells is None:
            self._large_faces.append(idx)
        else:
            for cell in cells:
                self._face_cells.setdefault(cell, []).append(idx)
        return idx

    def add_guide_point(self, point: Any, entity_id: str = "") -> int:
        pt = to_vec3(point)
        idx = len(self.guide_points)
        self.guide_points.append(IndexedGuide(idx=idx, origin=pt, direction=None, entity_id=entity_id))
        self._guide_pt_cells.setdefault(self._cell_for(pt), []).append(idx)
        self._expand_global_bounds(pt, pt)
        return idx

    def add_guide_line(self, origin: Any, direction: Any, entity_id: str = "") -> int:
        orig = to_vec3(origin)
        d = vec_norm(to_vec3(direction))
        idx = len(self.guide_lines)
        self.guide_lines.append(IndexedGuide(idx=idx, origin=orig, direction=d, entity_id=entity_id))
        return idx

    def add_shape(self, object_name: str, shape: Any) -> None:
        """Index vertices, edges (including circles/arcs), and planar faces from a Part.Shape."""
        if shape is None:
            return
        for vi, v in enumerate(getattr(shape, "Vertexes", [])):
            self.add_vertex(v.Point, entity_id=f"{object_name}.Vertex{vi + 1}")

        for ei, edge in enumerate(getattr(shape, "Edges", [])):
            eid = f"{object_name}.Edge{ei + 1}"
            curve = getattr(edge, "Curve", None)
            curve_type = curve.TypeId if curve is not None and hasattr(curve, "TypeId") else ""
            is_circ = curve_type in ("Part::GeomCircle", "Part::GeomArcOfCircle")
            verts = getattr(edge, "Vertexes", [])
            if len(verts) >= 2:
                start = verts[0].Point
                end = verts[-1].Point
            elif len(verts) == 1:
                start = verts[0].Point
                end = verts[0].Point
            else:
                start = edge.valueAt(edge.FirstParameter)
                end = edge.valueAt(edge.LastParameter)

            if is_circ:
                center = curve.Center
                normal = curve.Axis
                radius = float(curve.Radius)
                self.add_edge(
                    start,
                    end,
                    entity_id=eid,
                    is_circle=True,
                    center=center,
                    normal=normal,
                    radius=radius,
                )
            else:
                self.add_edge(start, end, entity_id=eid)

        for fi, face in enumerate(getattr(shape, "Faces", [])):
            fid = f"{object_name}.Face{fi + 1}"
            surf = getattr(face, "Surface", None)
            surf_type = surf.TypeId if surf is not None and hasattr(surf, "TypeId") else ""
            if surf_type == "Part::GeomPlane":
                bb = face.BoundBox
                u_mid = 0.5 * (face.ParameterRange[0] + face.ParameterRange[1])
                v_mid = 0.5 * (face.ParameterRange[2] + face.ParameterRange[3])
                normal = face.normalAt(u_mid, v_mid)
                origin = surf.Position
                poly = [v.Point for v in face.OuterWire.Vertexes] if hasattr(face, "OuterWire") else None
                self.add_face(
                    origin=origin,
                    normal=normal,
                    bbox_min=(bb.XMin, bb.YMin, bb.ZMin),
                    bbox_max=(bb.XMax, bb.YMax, bb.ZMax),
                    entity_id=fid,
                    polygon=poly,
                    part_face=face,
                )

    def rebuild_from_shapes(self, named_shapes: Iterable[Tuple[str, Any]]) -> None:
        """Clear and rebuild index from (name, Part.Shape) sequence."""
        self.clear()
        for name, shape in named_shapes:
            self.add_shape(name, shape)

    def _ray_visited_cells(
        self,
        ray: CameraRay,
        max_world_radius: float,
        max_ray_dist: float,
    ) -> Set[GridCell]:
        if self._global_min is None or self._global_max is None:
            return set()

        pad = max_world_radius + self.cell_size
        tmin = 0.0
        tmax = max_ray_dist
        for axis in range(3):
            bmin = self._global_min[axis] - pad
            bmax = self._global_max[axis] + pad
            d = ray.direction[axis]
            o = ray.origin[axis]
            if abs(d) < 1e-12:
                if o < bmin or o > bmax:
                    return set()
            else:
                inv_d = 1.0 / d
                t1 = (bmin - o) * inv_d
                t2 = (bmax - o) * inv_d
                if t1 > t2:
                    t1, t2 = t2, t1
                tmin = max(tmin, t1)
                tmax = min(tmax, t2)
                if tmin > tmax:
                    return set()

        # Walk clipped ray segment using step <= 0.5 * cell_size
        step = max(self.cell_size * 0.5, 1.0)
        neighbor_r = max(1, math.ceil(max_world_radius / self.cell_size))
        visited: Set[GridCell] = set()
        t = tmin
        while t <= tmax + 1e-6:
            pt = ray.point_at(min(t, tmax))
            cx, cy, cz = self._cell_for(pt)
            for dx in range(-neighbor_r, neighbor_r + 1):
                for dy in range(-neighbor_r, neighbor_r + 1):
                    for dz in range(-neighbor_r, neighbor_r + 1):
                        visited.add((cx + dx, cy + dy, cz + dz))
            t += step
        return visited

    def query_ray_candidates(
        self,
        ray: CameraRay,
        max_world_radius: float,
        max_ray_dist: float = 1e5,
    ) -> SpatialCandidates:
        """Return deduplicated geometric candidates near the ray corridor."""
        cells = self._ray_visited_cells(ray, max_world_radius, max_ray_dist)

        v_ids: Set[int] = set()
        m_ids: Set[int] = set()
        c_ids: Set[int] = set()
        q_ids: Set[int] = set()
        gp_ids: Set[int] = set()
        e_ids: Set[int] = set(self._large_edges)
        f_ids: Set[int] = set(self._large_faces)

        for cell in cells:
            if cell in self._vertex_cells:
                v_ids.update(self._vertex_cells[cell])
            if cell in self._midpoint_cells:
                m_ids.update(self._midpoint_cells[cell])
            if cell in self._center_cells:
                c_ids.update(self._center_cells[cell])
            if cell in self._quadrant_cells:
                q_ids.update(self._quadrant_cells[cell])
            if cell in self._guide_pt_cells:
                gp_ids.update(self._guide_pt_cells[cell])
            if cell in self._edge_cells:
                e_ids.update(self._edge_cells[cell])
            if cell in self._face_cells:
                f_ids.update(self._face_cells[cell])

        edges = [
            self.edges[i]
            for i in e_ids
            if ray_aabb_intersects(ray, self.edges[i].bbox_min, self.edges[i].bbox_max, pad=max_world_radius, max_dist=max_ray_dist)
        ]
        faces = [
            self.faces[i]
            for i in f_ids
            if ray_aabb_intersects(ray, self.faces[i].bbox_min, self.faces[i].bbox_max, pad=max_world_radius, max_dist=max_ray_dist)
        ]

        return SpatialCandidates(
            vertices=[self.vertices[i] for i in v_ids],
            midpoints=[self.edges[i] for i in m_ids],
            centers=[self.centers[i] for i in c_ids],
            quadrants=[self.quadrants[i] for i in q_ids],
            edges=edges,
            faces=faces,
            guide_points=[self.guide_points[i] for i in gp_ids],
            guide_lines=list(self.guide_lines),
        )
