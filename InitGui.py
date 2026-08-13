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

        command_list = ["SketchPrint_QuickDraw", "SketchPrint_PushPull", "SketchPrint_PrintExport"]
        
        self.appendToolbar("SketchPrint", command_list)
        self.appendMenu("SketchPrint", command_list)

    def GetClassName(self):
        return "Gui::PythonWorkbench"

FreeCADGui.addWorkbench(SketchPrintWorkbench())
