# FreeCAD SketchPrint Workbench GUI Initialization
# Este arquivo é executado pelo FreeCAD para registrar e inicializar a interface gráfica do Workbench.

import os
import inspect
import FreeCAD
import FreeCADGui

# Tenta usar __file__, se falhar, puxa o caminho pelo frame de execução
try:
    current_file = __file__
except NameError:
    current_file = inspect.getfile(inspect.currentframe())

dir_path = os.path.dirname(os.path.abspath(current_file))


class SketchPrintWorkbench(FreeCADGui.Workbench):
    """
    SketchPrint Workbench para FreeCAD.
    Focado em modelagem rápida e intuitiva para impressão 3D (estilo SketchUp).
    """

    MenuText = "SketchPrint"
    ToolTip = "Modelagem rápida para impressão 3D (estilo SketchUp)"

    # Caminho para o ícone padrão do Workbench
    Icon = os.path.join(
        dir_path,
        "Resources",
        "icons",
        "SketchPrint.svg"
    )

    def Initialize(self):
        """
        Método chamado quando o workbench é carregado pela primeira vez.
        Configura toolbars, menus e comandos personalizados.
        """
        import SketchPrint
        import SketchPrint.QuickDraw
        import SketchPrint.PushPull
        import SketchPrint.PrintExport

        # Lista de comandos da barra de ferramentas principal
        self.appendToolbar("Ferramentas SketchPrint", [
            "SketchPrint_QuickDraw",
            "SketchPrint_PushPull",
            "SketchPrint_PrintExport"
        ])
        
        # Estrutura de menu do Workbench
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
