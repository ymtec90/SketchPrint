"""RF-009 Interactive Push/Pull tool (P) with live preview, Ctrl new face, double-click, and Post-Adjust."""

from __future__ import annotations

from typing import Any, Dict, Optional

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.core.vcb_parser import VCBKind, VCBParseError, VCBValue
from sketchprint.geometry.face_utils import (
    NonPlanarFaceError,
    get_outward_face_normal,
    is_planar_face,
)
from sketchprint.objects.solid_proxy import apply_push_pull_to_solid
from sketchprint.tools.base_tool import InteractiveTool


class PushPullTool(InteractiveTool):
    """RF-009 Direct B-Rep Push/Pull tool."""

    tool_id = "push_pull"
    transaction_name = "SketchPrint Push/Pull"
    vcb_label = translate("SketchPrint", "Distancia:")
    vcb_mode = "length"
    accepts_vcb = True
    status_hint = translate(
        "SketchPrint",
        "Push/Pull (P): clique em face plana, arraste ou digite distancia | Ctrl = nova face | 2x = repetir",
    )

    def __init__(self, target_solid: Any = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.target_solid = target_solid
        self.create_new_face: bool = False
        self.last_distance: Optional[float] = None
        self.last_create_new_face: bool = False

    def toggle_new_face(self) -> bool:
        self.create_new_face = not self.create_new_face
        return self.create_new_face

    def validate_face(self, solid: Any, face_index: int) -> Any:
        shape = getattr(solid, "Shape", None)
        if shape is None or shape.isNull():
            raise ValueError("Target solid has no geometry")
        faces = list(shape.Faces)
        if face_index < 0 or face_index >= len(faces):
            raise IndexError(f"Face index {face_index} out of range")
        face = faces[face_index]
        if not is_planar_face(face):
            msg = translate("SketchPrint", "Push/Pull em faces curvas previsto para v2.1")
            self._notify_status(msg)
            raise NonPlanarFaceError(msg)
        return face

    def update_preview_prism(self, solid: Any, face_index: int, distance: float) -> None:
        if not self.overlay_manager.is_attached:
            return
        face = self.validate_face(solid, face_index)
        solids = list(getattr(solid.Shape, "Solids", []))
        owner = solids[0] if len(solids) == 1 else None
        out_n = get_outward_face_normal(face, owner)
        offset = out_n * float(distance)
        pts_base = [(v.Point.x, v.Point.y, v.Point.z) for v in face.OuterWire.Vertexes]
        pts_top = [(p[0] + offset.x, p[1] + offset.y, p[2] + offset.z) for p in pts_base]
        segs = []
        for i in range(len(pts_base)):
            j = (i + 1) % len(pts_base)
            segs.append((pts_top[i], pts_top[j]))
            segs.append((pts_base[i], pts_top[i]))

        from sketchprint.viewport.preview_mesh import (
            build_ghost_face_preview,
            build_wireframe_preview,
        )

        color = "#1E88E5" if distance >= 0 else "#E53935"
        nodes = [build_wireframe_preview(segs, color_hex=color, line_width=2.0)]
        if len(pts_top) >= 3:
            nodes.append(build_ghost_face_preview(pts_top, color_hex=color, transparency=0.7))
        self.overlay_manager.set_preview_nodes(nodes)

    def start_push_pull(
        self,
        solid: Any,
        face_index: int,
        distance: float,
        create_new_face: Optional[bool] = None,
    ) -> Any:
        """Execute Push/Pull on solid face inside atomic PostAdjustSession."""
        self.validate_face(solid, face_index)
        self.target_solid = solid
        cnf = self.create_new_face if create_new_face is None else bool(create_new_face)
        return self._execute_commit(
            {
                "solid": solid,
                "face_index": int(face_index),
                "distance": float(distance),
                "create_new_face": cnf,
            }
        )

    def repeat_last_push_pull(self, solid: Any, face_index: int) -> Any:
        """RF-009 double-click: repeat last signed Push/Pull distance."""
        if self.last_distance is None:
            raise RuntimeError("No previous Push/Pull distance recorded to repeat")
        return self.start_push_pull(
            solid=solid,
            face_index=face_index,
            distance=self.last_distance,
            create_new_face=self.last_create_new_face,
        )

    def build_post_adjust_params(self, vcb_value: VCBValue, previous_params: Any) -> Dict[str, Any]:
        if vcb_value.kind != VCBKind.LENGTH or vcb_value.value is None:
            raise VCBParseError("PushPullTool requires a scalar distance")
        updated = dict(previous_params)
        updated["distance"] = float(vcb_value.value)
        return updated

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        solid = params["solid"]
        res = apply_push_pull_to_solid(
            solid,
            face_index=params["face_index"],
            distance=params["distance"],
            create_new_face=params["create_new_face"],
        )
        self.last_distance = float(params["distance"])
        self.last_create_new_face = bool(params["create_new_face"])
        self.snap_engine.spatial_index.rebuild_from_shapes([(solid.Name, solid.Shape)])
        return res


class PushPullCommand:
    """FreeCAD GUI command registering interactive SketchPrint_PushPull v2.0 (RF-009)."""

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_PushPull.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "Push/Pull"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Empurrar/Puxar faces planas em tempo real com furo passante automatico (P)",
            ),
            "Accel": "P",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool("push_pull")
