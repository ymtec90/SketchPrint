import FreeCAD
import FreeCADGui

class SketchPrintWorkbench(FreeCADGui.Workbench):
    """Workbench SketchPrint para modelagem rápida voltada à impressão 3D."""

    MenuText = "SketchPrint"
    ToolTip = "Modelagem rápida estilo SketchUp para Impressão 3D"
    
    # Propriedade Icon removida temporariamente para blindar o carregamento contra erros de diretório.
    # O FreeCAD usará um ícone padrão com sucesso.

    def Initialize(self):
        """Inicializado quando o FreeCAD carrega o Workbench."""
        import QuickDraw
        import PrintExport
        from sketchprint.tools.select_tool import SelectCommand
        from sketchprint.tools.eraser_tool import EraserCommand
        from sketchprint.tools.line_tool import LineCommand
        from sketchprint.tools.rect_tools import RectangleCommand, RotatedRectangleCommand
        from sketchprint.tools.curve_tools import (
            Arc3PtCommand,
            ArcCommand,
            CircleCommand,
            PolygonCommand,
        )
        from sketchprint.tools.offset_tool import OffsetCommand
        from sketchprint.tools.push_pull_tool import PushPullCommand
        from sketchprint.tools.transform_tools import MoveCommand

        commands_to_register = {
            "SketchPrint_Select": SelectCommand(),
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
        }
        existing = set(FreeCADGui.listCommands())
        for cmd_name, cmd_obj in commands_to_register.items():
            if cmd_name not in existing:
                FreeCADGui.addCommand(cmd_name, cmd_obj)

        select_cmds = ["SketchPrint_Select", "SketchPrint_Eraser"]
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
        ]
        legacy_cmds = [
            "SketchPrint_QuickDraw",
            "SketchPrint_PrintExport",
        ]

        self.appendToolbar("SketchPrint - Selecao", select_cmds)
        self.appendToolbar("SketchPrint - Desenho", draw_cmds)
        self.appendToolbar("SketchPrint - Edicao 3D", edit_cmds)
        self.appendToolbar("SketchPrint", legacy_cmds)
        self.appendMenu("SketchPrint", select_cmds + draw_cmds + edit_cmds + legacy_cmds)

    def Activated(self):
        """Chamado quando o usuário entra no Workbench SketchPrint."""
        try:
            from sketchprint.workbench_controller import get_workbench_controller

            get_workbench_controller().on_workbench_activated()
        except Exception as exc:
            FreeCAD.Console.PrintWarning(f"SketchPrint: falha ao ativar controller ({exc})\n")

    def Deactivated(self):
        """Chamado quando o usuário sai do Workbench SketchPrint."""
        try:
            from sketchprint.workbench_controller import get_workbench_controller

            get_workbench_controller().on_workbench_deactivated()
        except Exception as exc:
            FreeCAD.Console.PrintWarning(f"SketchPrint: falha ao desativar controller ({exc})\n")

    def GetClassName(self):
        return "Gui::PythonWorkbench"

FreeCADGui.addWorkbench(SketchPrintWorkbench())
