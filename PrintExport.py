# FreeCAD SketchPrint Workbench - Comando PrintExport
# Ferramenta para exportação STL one-click no diretório temporário e envio automático para o PrusaSlicer.

import os
import inspect
import tempfile
import subprocess
import sys
import shutil
import FreeCAD
import FreeCADGui
import Part
import Mesh

# Resolução defensiva do caminho do diretório base do Addon com garantia total de fallback
try:
    dir_path = os.path.dirname(os.path.abspath(__file__))
except Exception:
    try:
        dir_path = os.path.dirname(os.path.abspath(inspect.getfile(inspect.currentframe())))
    except Exception as e:
        if hasattr(FreeCAD, "Console"):
            FreeCAD.Console.PrintError(f"SketchPrint (PrintExport): falha ao resolver dir_path ({e})\n")
        try:
            dir_path = os.path.join(FreeCAD.getUserAppDataDir(), "Mod", "SketchPrint")
        except Exception:
            dir_path = os.getcwd()


def get_icon_path(icon_name="SketchPrint.svg"):
    """Retorna o caminho absoluto do ícone com tratamento seguro de exceções."""
    try:
        path = os.path.join(dir_path, "Resources", "icons", icon_name)
        if os.path.exists(path):
            return path
    except Exception:
        pass
    return ""


class PrintExportCommand:
    """
    Comando PrintExport (One-Click):
    1. Valida se há ao menos um objeto selecionado e se possui a propriedade Shape (sólido válido).
    2. Exporta silenciosamente o objeto selecionado em STL no diretório temporário (/tmp).
    3. Executa assincronamente o PrusaSlicer via subprocess.Popen passando o arquivo STL.
    """

    def GetResources(self):
        return {
            'Pixmap': get_icon_path("PrintExport.svg"),
            'MenuText': 'Export to Slicer',
            'ToolTip': 'Exportar objeto selecionado para STL e abrir automaticamente no PrusaSlicer',
            'CmdType': 'ForEdit'
        }

    def IsActive(self):
        """O comando fica ativo quando a interface gráfica do FreeCAD estiver em execução."""
        return True

    def Activated(self):
        doc = FreeCAD.ActiveDocument
        if not doc:
            FreeCAD.Console.PrintError("PrintExport: Nenhum documento ativo encontrado.\n")
            return

        # 1. Validação de Seleção: deve haver ao menos um objeto selecionado com propriedade Shape
        selection = FreeCADGui.Selection.getSelection()
        if not selection:
            FreeCAD.Console.PrintError("PrintExport: Nenhum objeto selecionado. Selecione um sólido para exportar.\n")
            return

        selected_obj = selection[0]
        if not hasattr(selected_obj, "Shape") or selected_obj.Shape.isNull():
            FreeCAD.Console.PrintError("PrintExport: O objeto selecionado não possui a propriedade Shape (sólido válido).\n")
            return

        # 2. Exportação Temporária para sketchprint_export.stl
        temp_dir = tempfile.gettempdir()
        temp_file_path = os.path.join(temp_dir, "sketchprint_export.stl")

        try:
            Mesh.export([selected_obj], temp_file_path)
        except Exception as e:
            FreeCAD.Console.PrintError(f"PrintExport: Falha ao exportar a malha STL para '{temp_file_path}': {e}\n")
            return

        # 3. Integração Direta com o Fatiador (One-Click) via subprocess.Popen
        slicer_bin = shutil.which("prusa-slicer") or shutil.which("prusaslicer") or "prusa-slicer"
        try:
            subprocess.Popen([slicer_bin, temp_file_path])
            FreeCAD.Console.PrintMessage(
                f"PrintExport: Arquivo STL salvo com sucesso em '{temp_file_path}'. Abrindo PrusaSlicer ({slicer_bin})...\n"
            )
        except (FileNotFoundError, Exception) as e:
            # Fallback seguro caso o executável prusa-slicer não esteja disponível no PATH
            FreeCAD.Console.PrintWarning(
                f"PrintExport: STL salvo em '{temp_file_path}'. Não foi possível iniciar o PrusaSlicer ('{slicer_bin}'): {e}\n"
            )
            try:
                if sys.platform.startswith("linux"):
                    subprocess.Popen(["xdg-open", temp_file_path])
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", temp_file_path])
                elif sys.platform == "win32":
                    os.startfile(temp_file_path)
                FreeCAD.Console.PrintMessage(
                    f"PrintExport: Abrindo '{temp_file_path}' com a aplicação padrão do sistema...\n"
                )
            except Exception as ex:
                FreeCAD.Console.PrintError(
                    f"PrintExport: Não foi possível abrir o arquivo temporário exportado: {ex}\n"
                )


# Registra o comando no FreeCADGui
if hasattr(FreeCADGui, "addCommand"):
    FreeCADGui.addCommand("SketchPrint_PrintExport", PrintExportCommand())

