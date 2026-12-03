"""RF-016 Boolean tools with pre-flight manifold check and visual open-edge highlight."""

from __future__ import annotations

from typing import Any, Dict

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.geometry.manifold_check import NonManifoldError
from sketchprint.objects.solid_proxy import apply_boolean_on_objects
from sketchprint.tools.base_tool import InteractiveTool


class BooleanTool(InteractiveTool):
    """RF-016 Direct Boolean tool (Union, Subtract, Intersect, Trim)."""

    tool_id = "boolean_union"
    transaction_name = "SketchPrint Boolean"
    vcb_label = translate("SketchPrint", "Booleana:")
    vcb_mode = None
    accepts_vcb = False
    status_hint = translate(
        "SketchPrint",
        "Booleana: selecione solido alvo e solido ferramenta (requer solidos fechados manifold)",
    )

    def __init__(self, default_op: str = "union", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.default_op = default_op

    def execute_boolean_op(
        self,
        obj_a: Any,
        obj_b: Any,
        operation: str | None = None,
        keep_tool: bool = False,
    ) -> Any:
        op = operation or self.default_op
        try:
            return self._execute_commit(
                {
                    "obj_a": obj_a,
                    "obj_b": obj_b,
                    "operation": op,
                    "keep_tool": bool(keep_tool),
                }
            )
        except NonManifoldError as exc:
            self._highlight_open_edges(exc.report.open_edges)
            self._notify_status(str(exc))
            raise

    def _highlight_open_edges(self, open_edges: list[Any]) -> None:
        if not self.overlay_manager.is_attached or not open_edges:
            return
        from sketchprint.viewport.preview_mesh import build_wireframe_preview

        segs = []
        for e in open_edges:
            verts = getattr(e, "Vertexes", [])
            if len(verts) >= 2:
                p0, p1 = verts[0].Point, verts[-1].Point
                segs.append(((p0.x, p0.y, p0.z), (p1.x, p1.y, p1.z)))
        if segs:
            self.overlay_manager.set_preview_nodes(
                [build_wireframe_preview(segs, color_hex="#E53935", line_width=3.5)]
            )

    def apply_operation(self, params: Dict[str, Any]) -> Any:
        res = apply_boolean_on_objects(
            self.doc,
            params["obj_a"],
            params["obj_b"],
            operation=params["operation"],
            keep_tool=params["keep_tool"],
        )
        obj_a = params["obj_a"]
        if hasattr(obj_a, "Shape") and obj_a.Shape is not None and not obj_a.Shape.isNull():
            self.snap_engine.spatial_index.rebuild_from_shapes([(obj_a.Name, obj_a.Shape)])
        return res


class _BaseBooleanCommand:
    op_id = "boolean_union"
    icon_name = "SP_BooleanUnion.svg"
    menu_text = "Uniao Booleana"
    tooltip = "Unir dois solidos fechados (manifold)"

    def GetResources(self) -> Dict[str, str]:
        return {
            "Pixmap": get_icon_path(self.icon_name),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", self.menu_text),
            "ToolTip": QT_TRANSLATE_NOOP("SketchPrint", self.tooltip),
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        from sketchprint.workbench_controller import get_workbench_controller

        get_workbench_controller().activate_tool(self.op_id)


class BooleanUnionCommand(_BaseBooleanCommand):
    op_id = "boolean_union"
    icon_name = "SP_BooleanUnion.svg"
    menu_text = "Booleana: Uniao"
    tooltip = "Unir dois grupos ou solidos fechados"


class BooleanSubtractCommand(_BaseBooleanCommand):
    op_id = "boolean_subtract"
    icon_name = "SP_BooleanSubtract.svg"
    menu_text = "Booleana: Subtracao"
    tooltip = "Subtrair segundo solido do primeiro"


class BooleanIntersectCommand(_BaseBooleanCommand):
    op_id = "boolean_intersect"
    icon_name = "SP_BooleanIntersect.svg"
    menu_text = "Booleana: Intersecao"
    tooltip = "Manter apenas o volume comum entre dois solidos"


class BooleanTrimCommand(_BaseBooleanCommand):
    op_id = "boolean_trim"
    icon_name = "SP_BooleanTrim.svg"
    menu_text = "Booleana: Trim / Aparar"
    tooltip = "Subtrair mantendo o solido ferramenta"
