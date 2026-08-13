# FreeCAD SketchPrint Workbench GUI Initialization
# Este arquivo é executado pelo FreeCAD para registrar e inicializar a interface gráfica do Workbench.

import os
import inspect
import FreeCAD
import FreeCADGui

# Resolução defensiva do caminho do diretório base do Addon com garantia total de fallback
try:
    dir_path = os.path.dirname(os.path.abspath(__file__))
except Exception:
    try:
        dir_path = os.path.dirname(os.path.abspath(inspect.getfile(inspect.currentframe())))
    except Exception as e:
        if hasattr(FreeCAD, "Console"):
            FreeCAD.Console.PrintError(f"SketchPrint: falha ao resolver dir_path ({e})\n")
        try:
            dir_path = os.path.join(FreeCAD.getUserAppDataDir(), "Mod", "SketchPrint")
        except Exception:
            dir_path = os.getcwd()


class SketchPrintWorkbench(FreeCADGui.Workbench):
    """
    SketchPrint Workbench para FreeCAD.
    Focado em modelagem rápida e intuitiva para impressão 3D (estilo SketchUp).
    """

    MenuText = "SketchPrint"
    ToolTip = "Modelagem rápida para impressão 3D (estilo SketchUp)"

    # Pega o caminho absoluto do arquivo atual, independente de como o FreeCAD o chamou
    Icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Resources", "icons", "SketchPrint.svg")

    def Initialize(self):
        """
        Método chamado quando o workbench é carregado pela primeira vez.
        Configura toolbars, menus e comandos personalizados.
        """
        import QuickDraw
        import PushPull
        import PrintExport

        # Barra de ferramentas do Workbench
        self.appendToolbar("Ferramentas SketchPrint", [
            "SketchPrint_QuickDraw",
            "SketchPrint_PushPull",
            "SketchPrint_PrintExport"
        ])

        # Menu suspenso do Workbench
        self.appendMenu("SketchPrint", [
            "SketchPrint_QuickDraw",
            "SketchPrint_PushPull",
            "SketchPrint_PrintExport"
        ])

    def GetClassName(self):
        """
        Retorna a classe C++ subjacente do workbench.
        Para workbenches em Python puro no FreeCAD, retorna "Gui::PythonWorkbench".
        """
        return "Gui::PythonWorkbench"

    def Activated(self):
        """Método executado quando o usuário seleciona e ativa o Workbench."""
        FreeCAD.Console.PrintMessage("SketchPrint Workbench ativado.\n")

    def Deactivated(self):
        """Método executado quando o usuário troca para outro Workbench."""
        FreeCAD.Console.PrintMessage("SketchPrint Workbench desativado.\n")

    def ContextMenu(self, recipient):
        """Define comandos adicionais no menu de contexto (botão direito na área 3D)."""
        pass


# Registra o workbench na interface gráfica do FreeCAD
FreeCADGui.addWorkbench(SketchPrintWorkbench())
