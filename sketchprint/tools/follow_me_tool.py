"""RF-013 Follow Me (Sweep / Revolve) interactive tool."""

from __future__ import annotations

from typing import Any, Dict

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.objects.solid_proxy import apply_follow_me_to_solid
from sketchprint.tools.base_tool import InteractiveTool


class FollowMeTool(InteractiveTool):
    """RF-013 Follow Me path sweep tool."""

    tool_id = "follow_me"
    transaction_name = "SketchPrint Follow Me"
    vcb_label = translate("SketchPrint", "Follow Me:")
    vcb_mode = None
    accepts_vcb = False
    status_hint = translate(
        "SketchPrint",
        "Follow Me: selecione caminho continuo e clique na face de perfil a varrer",
    )

    def execute_follow_me_on_solid(
        self,
        solid: Any,
        profile_face_or_wire: Any,
        path_edges_or_wire: Any,
    ) -> Any:
        """Sweep profile along path and commit atomically on SketchPrint::Solid."""
        return self._execute_commit(
            {
                "solid": solid,
                "profile": profile_face_or_wire,
                "path": path_edges_or_wire,
            }
        )

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = params["solid"]
        res = apply_follow_me_to_solid(solid, params["profile"], params["path"])
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class FollowMeCommand:
    """FreeCAD GUI command registering SketchPrint_FollowMe (RF-013)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_FollowMe.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Follow Me"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Extrudar perfil planar ao longo de um caminho continuo de arestas",
            ),
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("follow_me")
