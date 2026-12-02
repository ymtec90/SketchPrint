"""RF-015 Quick Fillet and Chamfer tools with VCB Post-Adjust and tangent loops."""

from __future__ import annotations

from typing import Any, Dict, Sequence

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.core.vcb_parser import VCBKind, VCBParseError, VCBValue
from sketchprint.geometry.sweep_fillet import find_tangent_edge_loop
from sketchprint.objects.solid_proxy import apply_chamfer_to_solid, apply_fillet_to_solid
from sketchprint.tools.base_tool import InteractiveTool


class _EdgeModifierTool(InteractiveTool):
    vcb_mode = "length"
    accepts_vcb = True
    modifier_kind = "fillet"

    @staticmethod
    def select_tangent_loop(solid: Any, seed_edge_index: int) -> list[int]:
        return find_tangent_edge_loop(solid.Shape, seed_edge_index)

    def start_modify(
        self,
        solid: Any,
        edge_indices: Sequence[int],
        size: float,
    ) -> Any:
        return self._execute_commit(
            {
                "solid": solid,
                "edge_indices": [int(i) for i in edge_indices],
                "size": float(size),
            }
        )

    def build_post_adjust_params(self, vcb_value: VCBValue, previous_params: Any) -> Dict[str, Any]:
        if vcb_value.kind != VCBKind.LENGTH or vcb_value.value is None:
            raise VCBParseError("Fillet/Chamfer PostAdjust requires a scalar length")
        updated = dict(previous_params)
        updated["size"] = float(vcb_value.value)
        return updated


class FilletTool(_EdgeModifierTool):
    """RF-015 Quick Fillet tool."""

    tool_id = "fillet"
    transaction_name = "SketchPrint Fillet"
    vcb_label = translate("SketchPrint", "Raio Fillet:")
    modifier_kind = "fillet"
    status_hint = translate(
        "SketchPrint",
        "Fillet: selecione arestas, arraste ou digite o raio na VCB + Enter",
    )

    def start_fillet(self, solid: Any, edge_indices: Sequence[int], radius: float) -> Any:
        return self.start_modify(solid, edge_indices, radius)

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = params["solid"]
        res = apply_fillet_to_solid(solid, params["edge_indices"], params["size"])
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class ChamferTool(_EdgeModifierTool):
    """RF-015 Quick Chamfer tool."""

    tool_id = "chamfer"
    transaction_name = "SketchPrint Chamfer"
    vcb_label = translate("SketchPrint", "Chanfro:")
    modifier_kind = "chamfer"
    status_hint = translate(
        "SketchPrint",
        "Chanfro: selecione arestas, arraste ou digite a distancia na VCB + Enter",
    )

    def start_chamfer(self, solid: Any, edge_indices: Sequence[int], distance: float) -> Any:
        return self.start_modify(solid, edge_indices, distance)

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = params["solid"]
        res = apply_chamfer_to_solid(solid, params["edge_indices"], params["size"])
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class FilletCommand:
    """FreeCAD GUI command registering SketchPrint_Fillet (RF-015)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SketchPrint.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Fillet Rapido"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Arredondar arestas diretamente com ajuste via VCB",
            ),
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("fillet")


class ChamferCommand:
    """FreeCAD GUI command registering SketchPrint_Chamfer (RF-015)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SketchPrint.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Chanfro Rapido"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Chanfrar arestas diretamente com ajuste via VCB",
            ),
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("chamfer")
