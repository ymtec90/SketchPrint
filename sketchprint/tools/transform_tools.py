"""RF-010 Move / Copy tool (M) with *N /N linear arrays and VCB Post-Adjust."""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Sequence

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.core.vcb_parser import VCBKind, VCBParseError, VCBValue
from sketchprint.geometry.direct_transforms import generate_scale_handles
from sketchprint.inference.snap_types import Vec3
from sketchprint.objects.solid_proxy import (
    apply_move_copy_to_solid,
    apply_rotate_copy_to_solid,
    apply_scale_to_solid,
)
from sketchprint.tools.base_tool import InteractiveTool


class MoveTool(InteractiveTool):
    """RF-010 Move, Copy (Ctrl), and Linear Array (*N, /N) tool."""

    tool_id = "move"
    transaction_name = "SketchPrint Move/Copy"
    vcb_label = translate("SketchPrint", "Distancia / Array:")
    vcb_mode = None
    accepts_vcb = True
    status_hint = translate(
        "SketchPrint",
        "Mover/Copiar (M): clique origem e destino | Ctrl = copiar | *N ou /N na VCB para arrays",
    )

    def __init__(self, target_solid: Any = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.target_solid = target_solid
        self.copy_mode: bool = False

    def toggle_copy_mode(self) -> bool:
        self.copy_mode = not self.copy_mode
        return self.copy_mode

    def execute_move_or_copy(
        self,
        solid: Any,
        delta: Vec3,
        copy: Optional[bool] = None,
        array_mode: Optional[str] = None,
        count: int = 1,
        face_indices: Optional[Sequence[int]] = None,
        edge_indices: Optional[Sequence[int]] = None,
    ) -> Any:
        """Execute move, copy, or linear array inside atomic PostAdjustSession."""
        self.target_solid = solid
        use_copy = self.copy_mode if copy is None else bool(copy)
        return self._execute_commit(
            {
                "solid": solid,
                "delta": (float(delta[0]), float(delta[1]), float(delta[2])),
                "copy": use_copy,
                "array_mode": array_mode,
                "count": int(count),
                "face_indices": list(face_indices) if face_indices else None,
                "edge_indices": list(edge_indices) if edge_indices else None,
            }
        )

    def build_post_adjust_params(self, vcb_value: VCBValue, previous_params: Any) -> Dict[str, Any]:
        updated = dict(previous_params)
        if vcb_value.kind == VCBKind.LENGTH and vcb_value.value is not None:
            dx, dy, dz = previous_params["delta"]
            length = math.sqrt(dx * dx + dy * dy + dz * dz)
            if length <= 1e-12:
                raise VCBParseError("Cannot rescale zero-length move direction")
            scale = float(vcb_value.value) / length
            updated["delta"] = (dx * scale, dy * scale, dz * scale)
            return updated

        if vcb_value.kind == VCBKind.ARRAY_DIVIDE and vcb_value.count is not None:
            if not previous_params.get("copy"):
                raise VCBParseError("Array modifier /N requires copy mode (Ctrl)")
            updated["array_mode"] = "divide"
            updated["count"] = int(vcb_value.count)
            return updated

        if vcb_value.kind == VCBKind.ARRAY_MULTIPLY and vcb_value.count is not None:
            if not previous_params.get("copy"):
                raise VCBParseError("Array modifier *N requires copy mode (Ctrl)")
            updated["array_mode"] = "multiply"
            updated["count"] = int(vcb_value.count)
            return updated

        raise VCBParseError("MoveTool PostAdjust accepts length, *N, or /N")

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = params["solid"]
        res = apply_move_copy_to_solid(
            solid,
            delta=params["delta"],
            copy=params["copy"],
            array_mode=params["array_mode"],
            count=params["count"],
            face_indices=params["face_indices"],
            edge_indices=params["edge_indices"],
        )
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class MoveCommand:
    """FreeCAD GUI command registering SketchPrint_Move (RF-010)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SketchPrint.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Mover / Copiar"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Mover entidades ou copiar em arrays lineares *N e /N com Ctrl (M)",
            ),
            "Accel": "M",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("move")


class RotateTool(InteractiveTool):
    """RF-011 Rotate / Radial Array (*N, /N) tool (Q)."""

    tool_id = "rotate"
    transaction_name = "SketchPrint Rotate/Copy"
    vcb_label = translate("SketchPrint", "Angulo / Array:")
    vcb_mode = None
    accepts_vcb = True
    status_hint = translate(
        "SketchPrint",
        "Rotacionar (Q): defina pivo, braco e angulo | Ctrl = copiar | *N ou /N para arrays radiais",
    )

    def __init__(self, target_solid: Any = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.target_solid = target_solid
        self.copy_mode: bool = False
        self.snap_step_deg: Optional[float] = None

    def toggle_copy_mode(self) -> bool:
        self.copy_mode = not self.copy_mode
        return self.copy_mode

    def execute_rotate_or_copy(
        self,
        solid: Any,
        pivot: Vec3,
        axis: Vec3,
        angle_deg: float,
        copy: Optional[bool] = None,
        array_mode: Optional[str] = None,
        count: int = 1,
        snap_step_deg: Optional[float] = None,
    ) -> Any:
        """Execute rotation or radial copy array inside atomic PostAdjustSession."""
        self.target_solid = solid
        use_copy = self.copy_mode if copy is None else bool(copy)
        return self._execute_commit(
            {
                "solid": solid,
                "pivot": (float(pivot[0]), float(pivot[1]), float(pivot[2])),
                "axis": (float(axis[0]), float(axis[1]), float(axis[2])),
                "angle_deg": float(angle_deg),
                "copy": use_copy,
                "array_mode": array_mode,
                "count": int(count),
                "snap_step_deg": self.snap_step_deg if snap_step_deg is None else snap_step_deg,
            }
        )

    def build_post_adjust_params(self, vcb_value: VCBValue, previous_params: Any) -> Dict[str, Any]:
        updated = dict(previous_params)
        if vcb_value.kind in (VCBKind.ANGLE, VCBKind.LENGTH) and vcb_value.value is not None:
            updated["angle_deg"] = float(vcb_value.value)
            return updated
        if vcb_value.kind == VCBKind.ARRAY_DIVIDE and vcb_value.count is not None:
            if not previous_params.get("copy"):
                raise VCBParseError("Radial array /N requires copy mode (Ctrl)")
            updated["array_mode"] = "divide"
            updated["count"] = int(vcb_value.count)
            return updated
        if vcb_value.kind == VCBKind.ARRAY_MULTIPLY and vcb_value.count is not None:
            if not previous_params.get("copy"):
                raise VCBParseError("Radial array *N requires copy mode (Ctrl)")
            updated["array_mode"] = "multiply"
            updated["count"] = int(vcb_value.count)
            return updated
        raise VCBParseError("RotateTool PostAdjust accepts angle, *N, or /N")

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = params["solid"]
        res = apply_rotate_copy_to_solid(
            solid,
            pivot=params["pivot"],
            axis=params["axis"],
            angle_deg=params["angle_deg"],
            copy=params["copy"],
            array_mode=params["array_mode"],
            count=params["count"],
            snap_step_deg=params["snap_step_deg"],
        )
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class ScaleTool(InteractiveTool):
    """RF-012 26-Handle Scale & Mirror (-1) tool (S)."""

    tool_id = "scale"
    transaction_name = "SketchPrint Scale"
    vcb_label = translate("SketchPrint", "Escala:")
    vcb_mode = "scale"
    accepts_vcb = True
    status_hint = translate(
        "SketchPrint",
        "Escalar (S): arraste alca ou digite fator / -1 (espelho) / medida absoluta (ex: 250mm) | Ctrl = centro",
    )

    def __init__(self, target_solid: Any = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.target_solid = target_solid
        self.from_center: bool = False
        self.uniform_override: Optional[bool] = None

    def toggle_from_center(self) -> bool:
        self.from_center = not self.from_center
        return self.from_center

    def toggle_uniform(self) -> bool:
        self.uniform_override = False if self.uniform_override is True else True
        return self.uniform_override

    @staticmethod
    def get_handles(solid: Any) -> list:
        return generate_scale_handles(solid.Shape)

    def execute_scale(
        self,
        solid: Any,
        factors: Any = 1.0,
        handle_coords: Optional[tuple] = None,
        pivot: Optional[Vec3] = None,
        from_center: Optional[bool] = None,
        uniform: Optional[bool] = None,
        absolute_length_mm: Optional[float] = None,
    ) -> Any:
        """Execute scale/mirror inside atomic PostAdjustSession."""
        self.target_solid = solid
        fc = self.from_center if from_center is None else bool(from_center)
        uni = self.uniform_override if uniform is None else uniform
        return self._execute_commit(
            {
                "solid": solid,
                "factors": factors,
                "handle_coords": handle_coords,
                "pivot": pivot,
                "from_center": fc,
                "uniform": uni,
                "absolute_length_mm": absolute_length_mm,
            }
        )

    def build_post_adjust_params(self, vcb_value: VCBValue, previous_params: Any) -> Dict[str, Any]:
        updated = dict(previous_params)
        if vcb_value.kind == VCBKind.SCALE_ABSOLUTE and vcb_value.value is not None:
            updated["absolute_length_mm"] = float(vcb_value.value)
            return updated
        if vcb_value.kind == VCBKind.SCALE:
            updated["absolute_length_mm"] = None
            if vcb_value.values is not None and len(vcb_value.values) > 1:
                updated["factors"] = vcb_value.values
            elif vcb_value.value is not None:
                updated["factors"] = float(vcb_value.value)
            return updated
        raise VCBParseError("ScaleTool PostAdjust requires factor, sx;sy;sz, -1, or absolute length")

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = params["solid"]
        res = apply_scale_to_solid(
            solid,
            factors=params["factors"],
            pivot=params["pivot"],
            handle_coords=params["handle_coords"],
            from_center=params["from_center"],
            uniform=params["uniform"],
            absolute_length_mm=params["absolute_length_mm"],
        )
        if hasattr(solid, "Shape") and solid.Shape is not None and not solid.Shape.isNull():
            self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class RotateCommand:
    """FreeCAD GUI command registering SketchPrint_Rotate (RF-011)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SketchPrint.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Rotacionar / Copiar"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Rotacionar ao redor de eixo 3D ou criar arrays radiais *N e /N (Q)",
            ),
            "Accel": "Q",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("rotate")


class ScaleCommand:
    """FreeCAD GUI command registering SketchPrint_Scale (RF-012)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SketchPrint.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Escalar"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Redimensionar com 26 alcas, espelhar (-1) ou definir medida exata (S)",
            ),
            "Accel": "S",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("scale")
