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
        import PushPull
        import PrintExport
        from sketchprint.tools.select_tool import SelectCommand

        if "SketchPrint_Select" not in FreeCADGui.listCommands():
            FreeCADGui.addCommand("SketchPrint_Select", SelectCommand())

        command_list = [
            "SketchPrint_Select",
            "SketchPrint_QuickDraw",
            "SketchPrint_PushPull",
            "SketchPrint_PrintExport",
        ]

        self.appendToolbar("SketchPrint", command_list)
        self.appendMenu("SketchPrint", command_list)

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
