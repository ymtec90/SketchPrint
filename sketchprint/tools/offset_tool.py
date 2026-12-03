"""RF-008 Offset on Face tool (F) with double-click repeat and VCB Post-Adjust."""

from __future__ import annotations

from typing import Any, Dict, Optional

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.core.vcb_parser import VCBKind, VCBParseError, VCBValue
from sketchprint.objects.solid_proxy import apply_offset_to_solid
from sketchprint.tools.base_tool import InteractiveTool


class OffsetTool(InteractiveTool):
    """RF-008 planar face Offset tool (inward imprinting or outward ring)."""

    tool_id = "offset"
    transaction_name = "SketchPrint Offset"
    vcb_label = translate("SketchPrint", "Distancia:")
    vcb_mode = "length"
    accepts_vcb = True
    status_hint = translate(
        "SketchPrint",
        "Offset (F): clique na face, mova para dentro/fora ou digite distancia (2x repete ultima medida)",
    )

    def __init__(self, target_solid: Any = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.target_solid = target_solid
        self.target_face_index: int = 0
        self.inward: bool = True
        self.last_offset_distance: Optional[float] = None
        self.last_inward: bool = True

    def start_offset(
        self,
        solid: Any,
        face_index: int,
        distance: float,
        inward: bool = True,
    ) -> Any:
        """Execute an offset operation inside atomic PostAdjustSession."""
        self.target_solid = solid
        self.target_face_index = int(face_index)
        self.inward = bool(inward)
        return self._execute_commit(
            {
                "solid": solid,
                "face_index": int(face_index),
                "distance": abs(float(distance)),
                "inward": bool(inward),
            }
        )

    def repeat_last_offset(self, solid: Any, face_index: int) -> Any:
        """RF-008 double-click: repeat last used offset distance and direction."""
        if self.last_offset_distance is None:
            raise RuntimeError("No previous offset distance recorded to repeat")
        return self.start_offset(
            solid=solid,
            face_index=face_index,
            distance=self.last_offset_distance,
            inward=self.last_inward,
        )

    def build_post_adjust_params(self, vcb_value: VCBValue, previous_params: Any) -> Dict[str, Any]:
        if vcb_value.kind != VCBKind.LENGTH or vcb_value.value is None:
            raise VCBParseError("OffsetTool requires a scalar distance")
        updated = dict(previous_params)
        val = float(vcb_value.value)
        updated["distance"] = abs(val)
        if val < 0:
            updated["inward"] = not bool(previous_params.get("inward", True))
        return updated

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = params["solid"]
        res = apply_offset_to_solid(
            solid,
            face_index=params["face_index"],
            distance=params["distance"],
            inward=params["inward"],
        )
        self.last_offset_distance = float(params["distance"])
        self.last_inward = bool(params["inward"])
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class OffsetCommand:
    """FreeCAD GUI command registering SketchPrint_Offset (RF-008)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_Offset.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Offset"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Criar contorno paralelo interno ou externo em face plana (F)",
            ),
            "Accel": "F",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("offset")
