"""RF-017 Tape Measure (T), RF-018 Protractor, and RF-019 3D Dimensions tools."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.core.units_helper import format_angle, format_length
from sketchprint.core.vcb_parser import VCBKind, VCBParseError, VCBValue
from sketchprint.geometry.direct_transforms import scale_shape
from sketchprint.inference.raycaster import to_vec3, vec_add, vec_cross, vec_dist, vec_dot, vec_norm, vec_scale, vec_sub
from sketchprint.inference.snap_types import Vec3
from sketchprint.objects.guide_proxy import (
    create_dimension_3d,
    create_guide_line,
    create_guide_point,
    index_guides_into_spatial_index,
)
from sketchprint.objects.solid_proxy import is_sketchprint_solid, update_solid_shape
from sketchprint.tools.base_tool import InteractiveTool


def _rodrigues(vec: Vec3, axis_unit: Vec3, angle_deg: float) -> Vec3:
    rad = math.radians(float(angle_deg))
    c = math.cos(rad)
    s = math.sin(rad)
    dot = vec_dot(axis_unit, vec)
    cr = vec_cross(axis_unit, vec)
    return (
        vec[0] * c + cr[0] * s + axis_unit[0] * dot * (1.0 - c),
        vec[1] * c + cr[1] * s + axis_unit[1] * dot * (1.0 - c),
        vec[2] * c + cr[2] * s + axis_unit[2] * dot * (1.0 - c),
    )


class TapeMeasureTool(InteractiveTool):
    """RF-017 Tape Measure, infinite/point guide creation, and context rescaling (T)."""

    tool_id = "tape"
    transaction_name = "SketchPrint Tape Measure"
    vcb_label = translate("SketchPrint", "Comprimento:")
    vcb_mode = "length"
    accepts_vcb = True
    status_hint = translate(
        "SketchPrint",
        "Trena (T): meca entre 2 pontos | Ctrl = criar guia | Digite novo valor para redimensionar contexto",
    )

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.guide_mode: bool = True
        self.last_measured_distance: Optional[float] = None

    def toggle_guide_mode(self) -> bool:
        self.guide_mode = not self.guide_mode
        return self.guide_mode

    def measure_distance(self, p1: Any, p2: Any) -> float:
        d = vec_dist(to_vec3(p1), to_vec3(p2))
        self.last_measured_distance = d
        self._notify_vcb(self.vcb_label, format_length(d))
        return d

    def create_parallel_guide(
        self,
        edge_start: Any,
        edge_end: Any,
        offset_vec: Any,
        tag: str = "Untagged",
    ) -> Any:
        """Create an infinite GuideLine parallel to (edge_start -> edge_end) offset by offset_vec."""
        if self.doc is None:
            raise RuntimeError("TapeMeasureTool requires an active Document")
        a = to_vec3(edge_start)
        b = to_vec3(edge_end)
        off = to_vec3(offset_vec)
        edir = vec_norm(vec_sub(b, a))
        orig = vec_add(a, off)

        with self.tx_manager.transaction(self.doc, "SketchPrint GuideLine"):
            guide = create_guide_line(self.doc, origin=orig, direction=edir, tag=tag)
        index_guides_into_spatial_index(self.doc, self.snap_engine.spatial_index)
        return guide

    def create_point_guide(
        self,
        origin: Any,
        target: Any,
        tag: str = "Untagged",
    ) -> Any:
        """Create a construction GuidePoint at target with dashed tail from origin."""
        if self.doc is None:
            raise RuntimeError("TapeMeasureTool requires an active Document")
        orig = to_vec3(origin)
        tgt = to_vec3(target)
        self.measure_distance(orig, tgt)

        with self.tx_manager.transaction(self.doc, "SketchPrint GuidePoint"):
            gp = create_guide_point(self.doc, position=tgt, origin=orig, tag=tag)
        index_guides_into_spatial_index(self.doc, self.snap_engine.spatial_index)
        return gp

    def rescale_context(
        self,
        target_length_mm: float,
        measured_length_mm: Optional[float] = None,
        solids: Optional[Sequence[Any]] = None,
    ) -> float:
        """RF-017: Scale active context solids proportionally by target / measured."""
        if self.doc is None:
            raise RuntimeError("TapeMeasureTool requires an active Document")
        base = self.last_measured_distance if measured_length_mm is None else float(measured_length_mm)
        if base is None or base <= 1e-9:
            raise ValueError("Measure a non-zero reference distance before rescaling")
        target = float(target_length_mm)
        if target <= 1e-9:
            raise ValueError("Target rescale dimension must be > 0")

        factor = target / base
        targets = (
            list(solids)
            if solids is not None
            else [o for o in getattr(self.doc, "Objects", []) if is_sketchprint_solid(o)]
        )
        with self.tx_manager.transaction(self.doc, "SketchPrint Rescale Context"):
            for obj in targets:
                sh = getattr(obj, "Shape", None)
                if sh is None or sh.isNull():
                    continue
                res = scale_shape(sh, factors=factor, pivot=(0.0, 0.0, 0.0))
                update_solid_shape(obj, res.shape)
        return factor

    def on_vcb_commit(self, raw_text: str) -> Any:
        parsed = self.parse_vcb_input(raw_text)
        if parsed.kind == VCBKind.LENGTH and parsed.value is not None and self.last_measured_distance:
            return self.rescale_context(parsed.value)
        return super().on_vcb_commit(raw_text)


class ProtractorTool(InteractiveTool):
    """RF-018 Protractor angle measurement and angular GuideLine tool."""

    tool_id = "protractor"
    transaction_name = "SketchPrint Protractor"
    vcb_label = translate("SketchPrint", "Angulo:")
    vcb_mode = "angle"
    accepts_vcb = True
    status_hint = translate(
        "SketchPrint",
        "Transferidor: clique vertice, braco base e angulo (0.01 deg) | Ctrl = alternar GuideLine",
    )

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.guide_mode: bool = True
        self.last_measured_angle: Optional[float] = None

    def toggle_guide_mode(self) -> bool:
        self.guide_mode = not self.guide_mode
        return self.guide_mode

    def measure_angle(self, vertex: Any, arm1_pt: Any, arm2_pt: Any) -> float:
        """Measure angle in degrees between (vertex->arm1) and (vertex->arm2)."""
        v = to_vec3(vertex)
        d1 = vec_norm(vec_sub(to_vec3(arm1_pt), v))
        d2 = vec_norm(vec_sub(to_vec3(arm2_pt), v))
        dot = max(-1.0, min(1.0, vec_dot(d1, d2)))
        ang_deg = round(math.degrees(math.acos(dot)), 4)
        self.last_measured_angle = ang_deg
        self._notify_vcb(self.vcb_label, format_angle(ang_deg, precision=2))
        return ang_deg

    def create_angular_guide(
        self,
        vertex: Any,
        base_dir: Any,
        normal: Any,
        angle_deg: float,
        tag: str = "Untagged",
    ) -> Any:
        """Create an angular GuideLine rotated by angle_deg around normal."""
        if self.doc is None:
            raise RuntimeError("ProtractorTool requires an active Document")
        v = to_vec3(vertex)
        b = vec_norm(to_vec3(base_dir))
        n = vec_norm(to_vec3(normal))
        rot_dir = vec_norm(_rodrigues(b, n, float(angle_deg)))
        self.last_measured_angle = float(angle_deg)

        with self.tx_manager.transaction(self.doc, "SketchPrint Angular GuideLine"):
            guide = create_guide_line(self.doc, origin=v, direction=rot_dir, tag=tag)
        index_guides_into_spatial_index(self.doc, self.snap_engine.spatial_index)
        return guide


class Dimension3DTool(InteractiveTool):
    """RF-019 3D Linear and Radial/Diameter Dimensions tool."""

    tool_id = "dimension"
    transaction_name = "SketchPrint Dimension3D"
    vcb_label = translate("SketchPrint", "Cota 3D:")
    vcb_mode = None
    accepts_vcb = False
    status_hint = translate(
        "SketchPrint",
        "Cotas 3D: clique dois pontos (ou aresta/circulo) e posicione afastamento da cota",
    )

    def create_linear_dimension(
        self,
        p1: Any,
        p2: Any,
        offset: Any = (0.0, 0.0, 10.0),
        linked_obj: Any = None,
        start_v_idx: int = -1,
        end_v_idx: int = -1,
        tag: str = "Untagged",
    ) -> Any:
        if self.doc is None:
            raise RuntimeError("Dimension3DTool requires an active Document")
        with self.tx_manager.transaction(self.doc, "SketchPrint Dimension3D"):
            dim = create_dimension_3d(
                self.doc,
                start_pt=p1,
                end_pt=p2,
                dim_kind="linear",
                offset=offset,
                linked_obj=linked_obj,
                start_v_idx=start_v_idx,
                end_v_idx=end_v_idx,
                tag=tag,
            )
        return dim

    def create_radial_dimension(
        self,
        center: Any,
        radius: float,
        diameter: bool = False,
        offset: Any = (0.0, 0.0, 10.0),
        tag: str = "Untagged",
    ) -> Any:
        if self.doc is None:
            raise RuntimeError("Dimension3DTool requires an active Document")
        kind = "diameter" if diameter else "radius"
        with self.tx_manager.transaction(self.doc, "SketchPrint Radial Dimension3D"):
            dim = create_dimension_3d(
                self.doc,
                start_pt=center,
                dim_kind=kind,
                radius=radius,
                offset=offset,
                tag=tag,
            )
        return dim


class TapeMeasureCommand:
    """FreeCAD GUI command registering SketchPrint_TapeMeasure (RF-017)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_TapeMeasure.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Trena / Guias"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Medir distancias, criar linhas/pontos-guia e redimensionar escala (T)",
            ),
            "Accel": "T",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("tape")


class ProtractorCommand:
    """FreeCAD GUI command registering SketchPrint_Protractor (RF-018)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_Protractor.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Transferidor"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Medir angulos e criar linhas-guia angulares (0.01 deg)",
            ),
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("protractor")


class Dimension3DCommand:
    """FreeCAD GUI command registering SketchPrint_Dimension3D (RF-019)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_Dimension3D.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Cotas 3D"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Inserir cotas 3D lineares, radiais ou de diametro",
            ),
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("dimension")
