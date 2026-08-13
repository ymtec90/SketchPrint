# FreeCAD SketchPrint Workbench - Comando PushPull
# Ferramenta estilo SketchUp para extrusão rápida de sketches com lógica automática de corte e adição.

import os
import inspect
import FreeCAD
import FreeCADGui
import Part

# Resolução defensiva do caminho do diretório base do Addon com garantia total de fallback
try:
    dir_path = os.path.dirname(os.path.abspath(__file__))
except Exception:
    try:
        dir_path = os.path.dirname(os.path.abspath(inspect.getfile(inspect.currentframe())))
    except Exception as e:
        if hasattr(FreeCAD, "Console"):
            FreeCAD.Console.PrintError(f"SketchPrint (PushPull): falha ao resolver dir_path ({e})\n")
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


def set_visibility(obj, visible: bool):
    """Oculte ou exiba o objeto na Tree View de forma defensiva."""
    if obj is not None and hasattr(obj, "ViewObject") and obj.ViewObject is not None:
        try:
            obj.ViewObject.Visibility = visible
        except Exception:
            pass


class PushPullCommand:
    """
    Comando PushPull (Estilo SketchUp):
    1. Valida se há um Sketcher::SketchObject selecionado.
    2. Solicita a distância em milímetros ao usuário (QInputDialog.getDouble).
    3. Positivo: Crie uma extrusão (Part::Extrusion) na direção da Normal do sketch.
    4. Negativo: Crie uma extrusão no sentido oposto e execute um corte booleano (Part::Cut)
       subtraindo a nova extrusão do sólido base ancorado via sketch.AttachmentSupport[0][0].
    5. Gerencia a visibilidade dos objetos na árvore para manter apenas o resultado visível.
    """

    def GetResources(self):
        return {
            'Pixmap': get_icon_path("SketchPrint.svg"),
            'MenuText': 'Push/Pull',
            'ToolTip': 'Empurrar/Puxar (Extrudar ou Cortar) a partir de um esboço selecionado',
            'CmdType': 'ForEdit'
        }

    def IsActive(self):
        """O comando fica ativo quando a interface do FreeCAD estiver em execução."""
        return True

    def get_distance_input(self, default_val=10.0):
        """Abre janela de diálogo para o usuário inserir a distância em milímetros."""
        try:
            from PySide6 import QtWidgets
            QInputDialog = QtWidgets.QInputDialog
        except ImportError:
            try:
                from PySide2 import QtWidgets
                QInputDialog = QtWidgets.QInputDialog
            except ImportError:
                try:
                    from PySide import QtGui as QtWidgets
                    QInputDialog = QtWidgets.QInputDialog
                except ImportError:
                    try:
                        from PySide.QtGui import QInputDialog
                    except ImportError:
                        return default_val

        val, ok = QInputDialog.getDouble(
            None,
            "Push/Pull",
            "Distância (mm):",
            default_val,
            -10000.0,
            10000.0,
            2
        )
        return val if ok else None

    def Activated(self):
        doc = FreeCAD.ActiveDocument
        if not doc:
            FreeCAD.Console.PrintError("Push/Pull: Nenhum documento ativo encontrado.\n")
            return

        # 1. Validação de Seleção: Deve haver um Sketcher::SketchObject selecionado ativo
        selection = FreeCADGui.Selection.getSelection()
        sketch = None
        if selection:
            for sel_obj in selection:
                if hasattr(sel_obj, "isDerivedFrom") and sel_obj.isDerivedFrom("Sketcher::SketchObject"):
                    sketch = sel_obj
                    break

        if not sketch:
            FreeCAD.Console.PrintError(
                "Push/Pull: Seleção inválida. É necessário selecionar um Sketcher::SketchObject ativo.\n"
            )
            return

        # 2. Entrada de Dados (QInputDialog.getDouble)
        distance = self.get_distance_input()
        if distance is None or distance == 0:
            FreeCAD.Console.PrintMessage("Push/Pull: Operação cancelada ou distância nula.\n")
            return

        # 3. Lógica Booleana Automática (Push/Pull)
        # Direção da Normal do Sketch/Face
        normal_vec = FreeCAD.Vector(0, 0, 1)
        if hasattr(sketch, "Placement") and hasattr(sketch.Placement, "Rotation"):
            normal_vec = sketch.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))

        # Identificar Sólido Base via sketch.AttachmentSupport[0][0]
        base_solid = None
        if hasattr(sketch, "AttachmentSupport") and sketch.AttachmentSupport and len(sketch.AttachmentSupport) > 0:
            try:
                base_solid = sketch.AttachmentSupport[0][0]
            except (IndexError, TypeError, KeyError):
                base_solid = None

        result_obj = None

        if distance > 0:
            # POSITIVO (Empurrar / Adicionar): Extrusão na direção da Normal + União Booleana (Fuse)
            ext_obj = doc.addObject("Part::Extrusion", "PushPull_Extrusion")
            ext_obj.Base = sketch
            ext_obj.DirMode = "Custom"
            ext_obj.Dir = normal_vec
            ext_obj.LengthFwd = distance
            ext_obj.LengthRev = 0.0
            ext_obj.Solid = True

            doc.recompute()

            if base_solid:
                # Executa união booleana (Part::Fuse) unindo o sólido base e a nova extrusão em um único objeto
                fuse_obj = doc.addObject("Part::Fuse", "PushPull_Fuse")
                fuse_obj.Base = base_solid
                fuse_obj.Tool = ext_obj

                doc.recompute()

                # Gerenciamento da Árvore: Oculta Sketch, Sólido Base original e Extrusão intermediária
                set_visibility(sketch, False)
                set_visibility(base_solid, False)
                set_visibility(ext_obj, False)
                set_visibility(fuse_obj, True)

                result_obj = fuse_obj
                FreeCAD.Console.PrintMessage(
                    f"Push/Pull: União booleana (Fuse) de {distance:.2f} mm executada em '{base_solid.Label}'.\n"
                )
            else:
                # Caso não haja sólido base ancorado via AttachmentSupport
                set_visibility(sketch, False)
                set_visibility(ext_obj, True)
                result_obj = ext_obj
                FreeCAD.Console.PrintMessage(f"Push/Pull: Extrusão de {distance:.2f} mm criada com sucesso.\n")

        else:
            # NEGATIVO (Puxar / Cortar): Extrusão no sentido oposto + Corte Booleano
            abs_dist = abs(distance)
            opposite_dir = -normal_vec

            ext_obj = doc.addObject("Part::Extrusion", "PushPull_Extrusion")
            ext_obj.Base = sketch
            ext_obj.DirMode = "Custom"
            ext_obj.Dir = opposite_dir
            ext_obj.LengthFwd = abs_dist
            ext_obj.LengthRev = 0.0
            ext_obj.Solid = True

            doc.recompute()

            if base_solid:
                # Executa corte booleano (Part::Cut) subtraindo a extrusão do sólido base
                cut_obj = doc.addObject("Part::Cut", "PushPull_Cut")
                cut_obj.Base = base_solid
                cut_obj.Tool = ext_obj

                doc.recompute()

                # Gerenciamento da Árvore: Oculta Base, Sketch e a Extrusão intermediária, deixando apenas o Corte visível
                set_visibility(base_solid, False)
                set_visibility(sketch, False)
                set_visibility(ext_obj, False)
                set_visibility(cut_obj, True)

                result_obj = cut_obj
                FreeCAD.Console.PrintMessage(
                    f"Push/Pull: Corte booleano de {abs_dist:.2f} mm executado em '{base_solid.Label}'.\n"
                )
            else:
                # Caso não haja sólido base ancorado via AttachmentSupport
                set_visibility(sketch, False)
                set_visibility(ext_obj, True)
                result_obj = ext_obj
                FreeCAD.Console.PrintWarning(
                    f"Push/Pull: Extrusão de {abs_dist:.2f} mm criada, mas nenhum sólido base foi identificado em AttachmentSupport[0][0] para o corte.\n"
                )

        # 5. Finalização: Recalcula documento e atualiza seleção
        doc.recompute()
        FreeCADGui.Selection.clearSelection()
        if result_obj:
            FreeCADGui.Selection.addSelection(result_obj)


# Registra o comando no FreeCADGui
if hasattr(FreeCADGui, "addCommand"):
    FreeCADGui.addCommand("SketchPrint_PushPull", PushPullCommand())


