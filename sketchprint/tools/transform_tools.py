"""RF-010 Move / Copy tool (M) with *N /N linear arrays and VCB Post-Adjust."""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Sequence

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.core.vcb_parser import VCBKind, VCBParseError, VCBValue
from sketchprint.inference.snap_types import Vec3
from sketchprint.objects.solid_proxy import apply_move_copy_to_solid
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
