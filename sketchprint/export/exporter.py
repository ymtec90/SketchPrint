"""Headless multi-format exporter (3MF, Binary STL, STEP) with manifold guard (RF-023, RNF-009)."""

from __future__ import annotations

import math
import pathlib
import re
import tempfile
import zipfile
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape as xml_escape

from sketchprint.export.slicer_registry import SlicerLaunchResult, launch_slicer_async
from sketchprint.geometry.manifold_check import (
    ObjectManifoldResult,
    extract_object_shape,
    validate_objects_manifold,
)
from sketchprint.geometry.tolerances import VERTEX_TOL
from sketchprint.objects.guide_proxy import is_construction_entity
from sketchprint.objects.tag_manager import TagManager


@dataclass
class ExportOptions:
    format: str = "3mf"
    linear_deflection: float = 0.05
    angular_deflection_deg: float = 10.0
    visible_only: bool = True
    validate_manifold: bool = True
    allow_non_manifold: bool = False


@dataclass
class ExportResult:
    success: bool
    format: str
    output_path: str
    object_count: int = 0
    manifold_reports: List[ObjectManifoldResult] = field(default_factory=list)
    open_edges: List[Any] = field(default_factory=list)
    message: str = ""


def _resolve_material_rgba(material_key: str) -> Tuple[float, float, float, float]:
    from sketchprint.tools.paint_tool import resolve_material_rgba

    return resolve_material_rgba(material_key)


def _rgba_to_3mf_hex(rgba: Tuple[float, float, float, float]) -> str:
    r = max(0, min(255, int(round(rgba[0] * 255.0))))
    g = max(0, min(255, int(round(rgba[1] * 255.0))))
    b = max(0, min(255, int(round(rgba[2] * 255.0))))
    a = max(0, min(255, int(round(rgba[3] * 255.0))))
    return f"#{r:02X}{g:02X}{b:02X}{a:02X}"


def _object_face_material_map(obj: Any) -> Tuple[Dict[int, str], str]:
    """Return (per_face_material_dict, override_material) for Solid, Group, or ComponentInstance."""
    from sketchprint.objects.component_proxy import (
        get_component_def_solid,
        is_component_instance,
    )
    from sketchprint.objects.group_proxy import get_group_solid, is_sketchprint_group

    override = str(getattr(obj, "MaterialOverride", "") or "")
    target = obj
    if is_sketchprint_group(obj):
        solid = get_group_solid(obj)
        if solid is not None:
            target = solid
            if not override:
                override = str(getattr(solid, "MaterialOverride", "") or "")
    elif is_component_instance(obj):
        linked = getattr(obj, "LinkedObject", None)
        solid = get_component_def_solid(linked) if linked is not None else None
        if solid is not None:
            target = solid

    raw_mats = dict(getattr(target, "FaceMaterials", {}) or {})
    parsed: Dict[int, str] = {}
    for k, v in raw_mats.items():
        if not v:
            continue
        try:
            parsed[int(k)] = str(v)
        except (TypeError, ValueError):
            continue
    return parsed, override


def collect_export_targets(
    doc: Any,
    selection: Optional[Sequence[Any]] = None,
    visible_only: bool = True,
) -> List[Any]:
    """Collect valid exportable objects from explicit selection or document Tag visibility."""
    if selection:
        targets: List[Any] = []
        for obj in selection:
            if obj is None or is_construction_entity(obj):
                continue
            if extract_object_shape(obj) is not None:
                targets.append(obj)
        if targets:
            return targets

    if doc is None:
        return []

    tm = TagManager()
    if visible_only:
        candidates = tm.get_visible_export_objects(doc, exclude_guides=True)
    else:
        from sketchprint.objects.component_proxy import is_component_def
        from sketchprint.objects.tag_manager import COMPONENTS_LIBRARY_NAME, TAG_STORE_NAME

        owned: set[str] = set()
        for obj in getattr(doc, "Objects", []):
            if getattr(obj, "TypeId", "") in ("App::Part", "App::Origin") or hasattr(obj, "Group"):
                for ch in getattr(obj, "Group", []):
                    owned.add(ch.Name)
        candidates = []
        for obj in getattr(doc, "Objects", []):
            if obj.Name in (TAG_STORE_NAME, COMPONENTS_LIBRARY_NAME) or obj.Name in owned:
                continue
            if getattr(obj, "TypeId", "") in ("App::Origin", "App::Line", "App::Plane", "App::Placement"):
                continue
            if is_component_def(obj) or is_construction_entity(obj):
                continue
            candidates.append(obj)

    return [obj for obj in candidates if extract_object_shape(obj) is not None]


def _clamp_deflections(options: ExportOptions) -> Tuple[float, float]:
    lin = max(0.005, float(options.linear_deflection))
    ang_deg = max(1.0, min(60.0, float(options.angular_deflection_deg)))
    return lin, math.radians(ang_deg)


def _export_stl(
    extracted: Sequence[Tuple[Any, Any]],
    output_path: pathlib.Path,
    lin_defl: float,
    ang_rad: float,
) -> None:
    import Mesh  # type: ignore
    import MeshPart  # type: ignore

    combined = Mesh.Mesh()
    for _obj, shape in extracted:
        mesh = MeshPart.meshFromShape(
            Shape=shape,
            LinearDeflection=lin_defl,
            AngularDeflection=ang_rad,
            Relative=False,
        )
        combined.addMesh(mesh)
    combined.write(str(output_path))


def _export_step(
    extracted: Sequence[Tuple[Any, Any]],
    output_path: pathlib.Path,
) -> None:
    import Part  # type: ignore

    shapes = [shape.copy() for _obj, shape in extracted]
    out_shape = shapes[0] if len(shapes) == 1 else Part.Compound(shapes)
    out_shape.exportStep(str(output_path))


def _match_triangle_face_index(
    tri_centroid: Tuple[float, float, float],
    faces_with_bbox: Sequence[Tuple[int, Any, Any]],
    FreeCAD: Any,
    Part: Any,
) -> int:
    cx, cy, cz = tri_centroid
    pt = FreeCAD.Vector(cx, cy, cz)
    vtx = Part.Vertex(pt)
    best_idx = -1
    best_dist = float("inf")
    pad = 0.25
    for fidx, face, bb in faces_with_bbox:
        if (
            cx < bb.XMin - pad
            or cx > bb.XMax + pad
            or cy < bb.YMin - pad
            or cy > bb.YMax + pad
            or cz < bb.ZMin - pad
            or cz > bb.ZMax + pad
        ):
            continue
        try:
            d = float(vtx.distToShape(face)[0])
        except Exception:
            continue
        if d < best_dist:
            best_dist = d
            best_idx = fidx
            if d <= 1e-4:
                break
    return best_idx


def _export_3mf(
    extracted: Sequence[Tuple[Any, Any]],
    output_path: pathlib.Path,
    lin_defl: float,
    ang_rad: float,
) -> None:
    import FreeCAD  # type: ignore
    import MeshPart  # type: ignore
    import Part  # type: ignore

    material_list: List[Tuple[str, str]] = []
    material_index: Dict[str, int] = {}

    def _register_material(mat_key: str) -> int:
        if mat_key not in material_index:
            material_index[mat_key] = len(material_list)
            hex_rgba = _rgba_to_3mf_hex(_resolve_material_rgba(mat_key))
            material_list.append((mat_key, hex_rgba))
        return material_index[mat_key]

    object_blocks: List[str] = []
    build_items: List[str] = []

    for obj_seq, (obj, shape) in enumerate(extracted):
        obj_id = 2 + obj_seq
        obj_label = xml_escape(str(getattr(obj, "Label", getattr(obj, "Name", f"Part_{obj_id}"))))
        face_mats, override_mat = _object_face_material_map(obj)

        mesh = MeshPart.meshFromShape(
            Shape=shape,
            LinearDeflection=lin_defl,
            AngularDeflection=ang_rad,
            Relative=False,
        )
        points, facets = mesh.Topology

        faces_with_bbox: List[Tuple[int, Any, Any]] = []
        if face_mats:
            for fidx, f in enumerate(getattr(shape, "Faces", [])):
                if fidx in face_mats:
                    faces_with_bbox.append((fidx, f, f.BoundBox))

        vert_lines = [
            f'     <vertex x="{p.x:.6f}" y="{p.y:.6f}" z="{p.z:.6f}" />'
            for p in points
        ]

        tri_lines: List[str] = []
        for v1, v2, v3 in facets:
            assigned_key = ""
            if faces_with_bbox:
                p1, p2, p3 = points[v1], points[v2], points[v3]
                centroid = (
                    (p1.x + p2.x + p3.x) / 3.0,
                    (p1.y + p2.y + p3.y) / 3.0,
                    (p1.z + p2.z + p3.z) / 3.0,
                )
                hit_fidx = _match_triangle_face_index(centroid, faces_with_bbox, FreeCAD, Part)
                if hit_fidx >= 0:
                    assigned_key = face_mats.get(hit_fidx, "")
            if not assigned_key and override_mat:
                assigned_key = override_mat

            if assigned_key:
                pidx = _register_material(assigned_key)
                tri_lines.append(
                    f'     <triangle v1="{v1}" v2="{v2}" v3="{v3}" pid="1" p1="{pidx}" />'
                )
            else:
                tri_lines.append(f'     <triangle v1="{v1}" v2="{v2}" v3="{v3}" />')

        obj_attr = ""
        if override_mat and not faces_with_bbox:
            pidx = _register_material(override_mat)
            obj_attr = f' pid="1" pindex="{pidx}"'

        object_blocks.append(
            "\n".join(
                [
                    f'  <object id="{obj_id}" type="model" name="{obj_label}"{obj_attr}>',
                    "   <mesh>",
                    "    <vertices>",
                    *vert_lines,
                    "    </vertices>",
                    "    <triangles>",
                    *tri_lines,
                    "    </triangles>",
                    "   </mesh>",
                    "  </object>",
                ]
            )
        )
        build_items.append(f'  <item objectid="{obj_id}" />')

    base_mat_block: List[str] = []
    if material_list:
        base_mat_block.append('  <basematerials id="1">')
        for mname, mcolor in material_list:
            base_mat_block.append(
                f'   <base name="{xml_escape(mname)}" displaycolor="{mcolor}" />'
            )
        base_mat_block.append("  </basematerials>")

    model_xml = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
            ' <metadata name="Application">SketchPrint</metadata>',
            " <resources>",
            *base_mat_block,
            *object_blocks,
            " </resources>",
            " <build>",
            *build_items,
            " </build>",
            "</model>",
            "",
        ]
    )

    content_types_xml = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
            ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />',
            ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />',
            "</Types>",
            "",
        ]
    )

    rels_xml = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
            ' <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" />',
            "</Relationships>",
            "",
        ]
    )

    with zipfile.ZipFile(str(output_path), mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml.encode("utf-8"))
        zf.writestr("_rels/.rels", rels_xml.encode("utf-8"))
        zf.writestr("3D/3dmodel.model", model_xml.encode("utf-8"))


def export_objects(
    doc: Any,
    output_path: str | pathlib.Path,
    options: Optional[ExportOptions] = None,
    selection: Optional[Sequence[Any]] = None,
) -> ExportResult:
    """Validate and export objects as 3MF, Binary STL, or analytic STEP."""
    opts = options or ExportOptions()
    fmt = (opts.format or "3mf").strip().lower().lstrip(".")
    if fmt == "stp":
        fmt = "step"
    out_path = pathlib.Path(output_path)

    targets = collect_export_targets(doc, selection=selection, visible_only=opts.visible_only)
    if not targets:
        return ExportResult(
            success=False,
            format=fmt,
            output_path=str(out_path),
            object_count=0,
            message="No valid objects found to export.",
        )

    reports = validate_objects_manifold(targets, tol=VERTEX_TOL)
    open_edges: List[Any] = []
    for rep in reports:
        if not rep.report.is_manifold:
            open_edges.extend(rep.report.open_edges)

    if opts.validate_manifold and not opts.allow_non_manifold:
        failed = [r for r in reports if not r.report.is_manifold]
        if failed:
            issues = "; ".join(
                f"{r.object_label}: {', '.join(r.report.issues)}" for r in failed
            )
            return ExportResult(
                success=False,
                format=fmt,
                output_path=str(out_path),
                object_count=len(targets),
                manifold_reports=reports,
                open_edges=open_edges,
                message=f"Non-manifold geometry detected: {issues}",
            )

    extracted: List[Tuple[Any, Any]] = []
    for obj in targets:
        sh = extract_object_shape(obj)
        if sh is not None and not sh.isNull():
            extracted.append((obj, sh))

    if not extracted:
        return ExportResult(
            success=False,
            format=fmt,
            output_path=str(out_path),
            object_count=0,
            manifold_reports=reports,
            open_edges=open_edges,
            message="Selected objects contain no exportable geometry.",
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    lin_defl, ang_rad = _clamp_deflections(opts)

    if fmt == "stl":
        _export_stl(extracted, out_path, lin_defl=lin_defl, ang_rad=ang_rad)
    elif fmt == "3mf":
        _export_3mf(extracted, out_path, lin_defl=lin_defl, ang_rad=ang_rad)
    elif fmt == "step":
        _export_step(extracted, out_path)
    else:
        return ExportResult(
            success=False,
            format=fmt,
            output_path=str(out_path),
            object_count=len(extracted),
            manifold_reports=reports,
            open_edges=open_edges,
            message=f"Unsupported export format: {fmt}",
        )

    return ExportResult(
        success=True,
        format=fmt,
        output_path=str(out_path),
        object_count=len(extracted),
        manifold_reports=reports,
        open_edges=open_edges,
        message=f"Exported {len(extracted)} object(s) to '{out_path}' ({fmt.upper()}).",
    )


def export_to_slicer(
    doc: Any,
    selection: Optional[Sequence[Any]] = None,
    options: Optional[ExportOptions] = None,
    slicer_profile: str = "auto",
    custom_slicer_path: str = "",
    temp_dir: Optional[str | pathlib.Path] = None,
    launch: bool = True,
    popen_fn: Callable[..., Any] = ...,  # type: ignore[assignment]
    platform_name: Optional[str] = None,
) -> Tuple[ExportResult, Optional[SlicerLaunchResult]]:
    """Export target objects into system temporary directory and launch slicer asynchronously."""
    import subprocess

    opts = options or ExportOptions()
    fmt = (opts.format or "3mf").strip().lower().lstrip(".")
    if fmt == "stp":
        fmt = "step"

    raw_doc_name = str(getattr(doc, "Name", "sketchprint") or "sketchprint")
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", raw_doc_name).strip("_") or "sketchprint"
    base_tmp = pathlib.Path(temp_dir) if temp_dir is not None else pathlib.Path(tempfile.gettempdir())
    out_file = base_tmp / f"{safe_name}_sketchprint.{fmt}"

    exp_res = export_objects(doc, out_file, options=opts, selection=selection)
    if not exp_res.success:
        return exp_res, None

    if not launch:
        return exp_res, None

    actual_popen = subprocess.Popen if popen_fn is ... else popen_fn
    launch_res = launch_slicer_async(
        file_path=exp_res.output_path,
        profile_id=slicer_profile,
        custom_path=custom_slicer_path,
        platform_name=platform_name,
        popen_fn=actual_popen,
    )
    return exp_res, launch_res
