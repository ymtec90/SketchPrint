"""GUI workbench registration following FreeCAD Workbench Starter Kit conventions."""

from __future__ import annotations

import FreeCAD
import FreeCADGui

from sketchprint import get_icon_path, translate
from sketchprint.core.i18n import register_translations


class SketchPrintWorkbench(FreeCADGui.Workbench):
    """SketchPrint v2.0: Direct B-Rep modeling (SketchUp-style) for FreeCAD 1.0+."""

    MenuText = "SketchPrint"
    ToolTip = translate(
        "SketchPrint",
        "Direct B-Rep modeling (SketchUp-style) for 3D printing & CAD",
    )
    Icon = get_icon_path("SketchPrint.svg")

    def Initialize(self) -> None:
        """Register all v2.0 tools, manufacturing commands, and 5 toolbars."""
        register_translations()

        import PrintExport
        import QuickDraw
        from sketchprint.tools.boolean_tools import (
            BooleanIntersectCommand,
            BooleanSubtractCommand,
            BooleanTrimCommand,
            BooleanUnionCommand,
        )
        from sketchprint.tools.curve_tools import (
            Arc3PtCommand,
            ArcCommand,
            CircleCommand,
            PolygonCommand,
        )
        from sketchprint.tools.eraser_tool import EraserCommand
        from sketchprint.tools.export_commands import (
            ExportFileCommand,
            ExportToSlicerCommand,
            ValidateManifoldCommand,
        )
        from sketchprint.tools.fillet_tool import ChamferCommand, FilletCommand
        from sketchprint.tools.follow_me_tool import FollowMeCommand
        from sketchprint.tools.line_tool import LineCommand
        from sketchprint.tools.measure_tools import (
            Dimension3DCommand,
            ProtractorCommand,
            TapeMeasureCommand,
        )
        from sketchprint.tools.offset_tool import OffsetCommand
        from sketchprint.tools.paint_tool import (
            ExplodeCommand,
            MakeComponentCommand,
            MakeGroupCommand,
            MakeUniqueCommand,
            PaintBucketCommand,
        )
        from sketchprint.tools.push_pull_tool import PushPullCommand
        from sketchprint.tools.quick_sketch_bridge import (
            ImprintQuickSketchCommand,
            QuickSketchCommand,
        )
        from sketchprint.tools.rect_tools import RectangleCommand, RotatedRectangleCommand
        from sketchprint.tools.select_tool import SelectCommand
        from sketchprint.tools.transform_tools import MoveCommand, RotateCommand, ScaleCommand
        from sketchprint.ui.preferences_page import PreferencesCommand

        commands_to_register = {
            "SketchPrint_Select": SelectCommand(),
            "SketchPrint_MakeGroup": MakeGroupCommand(),
            "SketchPrint_MakeComponent": MakeComponentCommand(),
            "SketchPrint_MakeUnique": MakeUniqueCommand(),
            "SketchPrint_Explode": ExplodeCommand(),
            "SketchPrint_Eraser": EraserCommand(),
            "SketchPrint_Line": LineCommand(),
            "SketchPrint_Rectangle": RectangleCommand(),
            "SketchPrint_RotatedRectangle": RotatedRectangleCommand(),
            "SketchPrint_Circle": CircleCommand(),
            "SketchPrint_Arc": ArcCommand(),
            "SketchPrint_Arc3Pt": Arc3PtCommand(),
            "SketchPrint_Polygon": PolygonCommand(),
            "SketchPrint_Offset": OffsetCommand(),
            "SketchPrint_PushPull": PushPullCommand(),
            "SketchPrint_Move": MoveCommand(),
            "SketchPrint_Rotate": RotateCommand(),
            "SketchPrint_Scale": ScaleCommand(),
            "SketchPrint_FollowMe": FollowMeCommand(),
            "SketchPrint_Fillet": FilletCommand(),
            "SketchPrint_Chamfer": ChamferCommand(),
            "SketchPrint_BooleanUnion": BooleanUnionCommand(),
            "SketchPrint_BooleanSubtract": BooleanSubtractCommand(),
            "SketchPrint_BooleanIntersect": BooleanIntersectCommand(),
            "SketchPrint_BooleanTrim": BooleanTrimCommand(),
            "SketchPrint_TapeMeasure": TapeMeasureCommand(),
            "SketchPrint_Protractor": ProtractorCommand(),
            "SketchPrint_Dimension3D": Dimension3DCommand(),
            "SketchPrint_PaintBucket": PaintBucketCommand(),
            "SketchPrint_ExportToSlicer": ExportToSlicerCommand(),
            "SketchPrint_PrintExport": ExportToSlicerCommand(),
            "SketchPrint_ExportFile": ExportFileCommand(),
            "SketchPrint_ValidateManifold": ValidateManifoldCommand(),
            "SketchPrint_QuickSketch": QuickSketchCommand(),
            "SketchPrint_ImprintQuickSketch": ImprintQuickSketchCommand(),
            "SketchPrint_Preferences": PreferencesCommand(),
        }
        existing = set(FreeCADGui.listCommands())
        for cmd_name, cmd_obj in commands_to_register.items():
            if cmd_name not in existing:
                FreeCADGui.addCommand(cmd_name, cmd_obj)

        # Keep explicit references to v1.0 legacy modules verified above
        _ = (QuickDraw, PrintExport)

        select_cmds = [
            "SketchPrint_Select",
            "SketchPrint_MakeGroup",
            "SketchPrint_MakeComponent",
            "SketchPrint_MakeUnique",
            "SketchPrint_Explode",
            "SketchPrint_Eraser",
        ]
        draw_cmds = [
            "SketchPrint_Line",
            "SketchPrint_Rectangle",
            "SketchPrint_RotatedRectangle",
            "SketchPrint_Circle",
            "SketchPrint_Arc",
            "SketchPrint_Arc3Pt",
            "SketchPrint_Polygon",
            "SketchPrint_Offset",
        ]
        edit_cmds = [
            "SketchPrint_PushPull",
            "SketchPrint_Move",
            "SketchPrint_Rotate",
            "SketchPrint_Scale",
            "SketchPrint_FollowMe",
            "SketchPrint_Fillet",
            "SketchPrint_Chamfer",
            "SketchPrint_BooleanUnion",
            "SketchPrint_BooleanSubtract",
            "SketchPrint_BooleanIntersect",
            "SketchPrint_BooleanTrim",
        ]
        construct_cmds = [
            "SketchPrint_TapeMeasure",
            "SketchPrint_Protractor",
            "SketchPrint_Dimension3D",
            "SketchPrint_PaintBucket",
        ]
        manufacturing_cmds = [
            "SketchPrint_ExportToSlicer",
            "SketchPrint_ExportFile",
            "SketchPrint_ValidateManifold",
            "SketchPrint_QuickSketch",
            "SketchPrint_ImprintQuickSketch",
            "SketchPrint_Preferences",
        ]

        self.appendToolbar("SketchPrint - Selecao", select_cmds)
        self.appendToolbar("SketchPrint - Desenho", draw_cmds)
        self.appendToolbar("SketchPrint - Edicao 3D", edit_cmds)
        self.appendToolbar("SketchPrint - Construcao", construct_cmds)
        self.appendToolbar("SketchPrint - Fabricacao", manufacturing_cmds)
        self.appendMenu(
            "SketchPrint",
            select_cmds + draw_cmds + edit_cmds + construct_cmds + manufacturing_cmds,
        )

    def ContextMenu(self, recipient: str) -> None:  # noqa: N802
        self.appendContextMenu(
            "SketchPrint",
            [
                "SketchPrint_Select",
                "SketchPrint_PushPull",
                "SketchPrint_MakeGroup",
                "SketchPrint_MakeComponent",
                "SketchPrint_Explode",
                "SketchPrint_ValidateManifold",
                "SketchPrint_ExportToSlicer",
            ],
        )

    def Activated(self) -> None:
        """Called when the user switches into SketchPrintWorkbench."""
        try:
            from sketchprint.workbench_controller import get_workbench_controller

            get_workbench_controller().on_workbench_activated()
        except Exception as exc:
            FreeCAD.Console.PrintWarning(f"SketchPrint: falha ao ativar controller ({exc})\n")

    def Deactivated(self) -> None:
        """Called when the user switches away from SketchPrintWorkbench."""
        try:
            from sketchprint.workbench_controller import get_workbench_controller

            get_workbench_controller().on_workbench_deactivated()
        except Exception as exc:
            FreeCAD.Console.PrintWarning(f"SketchPrint: falha ao desativar controller ({exc})\n")

    def GetClassName(self) -> str:
        return "Gui::PythonWorkbench"


if (
    hasattr(FreeCADGui, "listWorkbenches")
    and "SketchPrintWorkbench" not in FreeCADGui.listWorkbenches()
):
    FreeCADGui.addWorkbench(SketchPrintWorkbench())
