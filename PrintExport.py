# FreeCAD SketchPrint Workbench - Comando PrintExport
# Ferramenta para validação manifold, exportação em 3MF/STL e envio automático para fatiadores (PrusaSlicer, OrcaSlicer).

import os
import inspect
import shutil
import subprocess
import sys
import FreeCAD
import FreeCADGui
import Part
import Mesh
import MeshPart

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


def validate_manifold_solid(shape):
    """
    Verifica se a forma selecionada é um sólido estanque (manifold/watertight)
    e topologicamente válido para impressão 3D.
    """
    is_ok = True
    warnings = []

    if not hasattr(shape, "Solids") or len(shape.Solids) == 0:
        warnings.append("A seleção não contém um sólido 3D (superfície aberta ou apenas linhas).")
        is_ok = False
        return is_ok, warnings

    if hasattr(shape, "isClosed") and not shape.isClosed():
        warnings.append("A geometria do sólido NÃO é fechada (não é estanque / watertight).")
        is_ok = False

    if hasattr(shape, "isValid") and not shape.isValid():
        warnings.append("Foram identificadas falhas de integridade topológica OpenCASCADE na geometria.")
        is_ok = False

    return is_ok, warnings


class PrintExportCommand:
    """
    Comando PrintExport:
    1. Valida se o objeto selecionado é um sólido manifold válido para impressão 3D.
    2. Converte e exporta diretamente para .3mf (formato preferencial) ou .stl no diretório do documento.
    3. Invoca automaticamente o fatiador (PrusaSlicer/OrcaSlicer/etc.) passando a malha exportada.
    """

    def GetResources(self):
        return {
            'Pixmap': get_icon_path("SketchPrint.svg"),
            'MenuText': 'Exportar para Impressão 3D (PrusaSlicer)',
            'ToolTip': 'Validar Manifold, exportar 3MF e enviar diretamente para o fatiador PrusaSlicer',
            'CmdType': 'ForEdit'
        }

    def IsActive(self):
        """O comando fica ativo quando há a interface gráfica do FreeCAD em execução."""
        return True

    def Activated(self):
        doc = FreeCAD.ActiveDocument
        if not doc:
            FreeCAD.Console.PrintError("PrintExport: Nenhum documento ativo.\n")
            return

        selection = FreeCADGui.Selection.getSelection()
        if not selection:
            FreeCAD.Console.PrintWarning("PrintExport: Selecione o objeto 3D que deseja exportar para impressão.\n")
            return

        target_obj = selection[0]
        if not hasattr(target_obj, "Shape") or target_obj.Shape.isNull():
            FreeCAD.Console.PrintError("PrintExport: O objeto selecionado não possui geometria 3D válida.\n")
            return

        shape = target_obj.Shape

        # 1. Validação de Manifold e Topologia
        is_valid, warnings = validate_manifold_solid(shape)
        if not is_valid:
            FreeCAD.Console.PrintWarning("=== RELATÓRIO DE DEFEITOS DA GEOMETRIA (IMPRESSÃO 3D) ===\n")
            for warn in warnings:
                FreeCAD.Console.PrintWarning(f"  ⚠️  {warn}\n")
            FreeCAD.Console.PrintWarning("Dica: Corrija a geometria do modelo para evitar erros ao fatiar.\n")
        else:
            FreeCAD.Console.PrintMessage("PrintExport: Validação de sólido estanque (manifold) concluída com sucesso! ✅\n")

        # 2. Determinar o diretório de destino do arquivo exportado
        if doc.FileName:
            export_dir = os.path.dirname(doc.FileName)
        else:
            export_dir = os.path.expanduser("~/Documents")
            if not os.path.exists(export_dir):
                export_dir = os.path.expanduser("~")

        clean_label = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in target_obj.Label)
        export_file_3mf = os.path.join(export_dir, f"{clean_label}_SketchPrint.3mf")

        # 3. Converter para malha de alta precisão e exportar em 3MF
        final_export_file = export_file_3mf
        try:
            mesh = MeshPart.meshFromShape(shape, LinearDeflection=0.05, AngularDeflection=0.25)
            mesh.write(export_file_3mf)
            FreeCAD.Console.PrintMessage(f"PrintExport: Arquivo 3MF gerado com sucesso em:\n   '{export_file_3mf}'\n")
        except Exception as e:
            # Fallback para STL caso 3MF apresente incompatibilidade no ambiente
            export_file_stl = os.path.join(export_dir, f"{clean_label}_SketchPrint.stl")
            try:
                Mesh.export([target_obj], export_file_stl)
                final_export_file = export_file_stl
                FreeCAD.Console.PrintMessage(f"PrintExport: Arquivo STL gerado em:\n   '{export_file_stl}'\n")
            except Exception as ex:
                FreeCAD.Console.PrintError(f"PrintExport: Falha ao exportar a malha (3MF/STL): {ex}\n")
                return

        # 4. Enviar o arquivo exportado para o PrusaSlicer
        self.launch_slicer(final_export_file)

    def launch_slicer(self, filepath):
        """Busca fatiadores instalados no sistema e os executa abrindo a peça exportada."""
        slicer_candidates = [
            "prusa-slicer",
            "prusaslicer",
            "OrcaSlicer",
            "orca-slicer",
            "bambustudio",
            "bambu-studio",
            "slic3r"
        ]

        found_slicer = None
        for candidate in slicer_candidates:
            path = shutil.which(candidate)
            if path:
                found_slicer = path
                break

        if found_slicer:
            try:
                subprocess.Popen([found_slicer, filepath])
                FreeCAD.Console.PrintMessage(
                    f"PrintExport: Enviado com sucesso para o fatiador '{os.path.basename(found_slicer)}'! 🚀\n"
                )
                return
            except Exception as e:
                FreeCAD.Console.PrintWarning(f"PrintExport: Erro ao executar o fatiador '{found_slicer}': {e}\n")

        # Se nenhum fatiador for encontrado no PATH, tenta abrir com o programa padrão associado do sistema operacional
        FreeCAD.Console.PrintMessage(
            "PrintExport: Nenhum fatiador encontrado no PATH do sistema. Abrindo arquivo com o programa padrão...\n"
        )
        try:
            if sys.platform.startswith("linux"):
                subprocess.Popen(["xdg-open", filepath])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", filepath])
            elif sys.platform == "win32":
                os.startfile(filepath)
        except Exception as e:
            FreeCAD.Console.PrintWarning(f"PrintExport: Não foi possível abrir automaticamente o arquivo exportado: {e}\n")


# Registra o comando no FreeCADGui
FreeCADGui.addCommand("SketchPrint_PrintExport", PrintExportCommand())
