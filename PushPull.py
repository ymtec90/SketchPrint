# FreeCAD SketchPrint Workbench - Comando PushPull
# Ferramenta estilo SketchUp para extrusão rápida de sketches/faces com lógica automática de corte e adição.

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


class PushPullCommand:
    """
    Comando PushPull (Estilo SketchUp):
    1. Permite selecionar um Sketch fechado ou uma face 2D/3D.
    2. Aceita entrada de valor numérico para a distância de extrusão (mm).
    3. Detecta a direção da extrusão:
       - Se for para DENTRO de um sólido existente -> realiza corte booleano (Pocket).
       - Se for para FORA ou em espaço livre -> realiza adição de material (Pad).
    """

    def GetResources(self):
        return {
            'Pixmap': get_icon_path("SketchPrint.svg"),
            'MenuText': 'Push/Pull',
            'ToolTip': 'Extrudar face ou sketch (Adicionar/Cortar material estilo SketchUp)',
            'CmdType': 'ForEdit'
        }

    def IsActive(self):
        """O comando fica ativo quando há a interface do FreeCAD em execução."""
        return True

    def Activated(self):
        doc = FreeCAD.ActiveDocument
        if not doc:
            FreeCAD.Console.PrintError("Push/Pull: Nenhum documento ativo encontrado.\n")
            return

        # 1. Obter a seleção atual na viewport
        selection = FreeCADGui.Selection.getSelectionEx()
        if not selection:
            FreeCAD.Console.PrintWarning(
                "Push/Pull: Selecione um Sketch fechado ou uma face plana antes de acionar o Push/Pull.\n"
            )
            return

        selected_info = selection[0]
        selected_obj = selected_info.Object
        sub_names = selected_info.SubElementNames
        sub_objs = selected_info.SubObjects

        base_shape = None
        face_name = None

        # Identifica se a seleção é um Sketcher::SketchObject ou uma Face
        if selected_obj.isDerivedFrom("Sketcher::SketchObject"):
            if hasattr(selected_obj, "Shape") and selected_obj.Shape.Wires:
                try:
                    base_shape = Part.Face(selected_obj.Shape.Wires[0])
                except Exception:
                    base_shape = selected_obj.Shape
        elif sub_objs and isinstance(sub_objs[0], Part.Face):
            base_shape = sub_objs[0]
            if sub_names:
                face_name = sub_names[0]
        elif hasattr(selected_obj, "Shape") and selected_obj.Shape.Faces:
            base_shape = selected_obj.Shape.Faces[0]

        if not base_shape:
            FreeCAD.Console.PrintError("Push/Pull: Não foi possível determinar uma face plana válida para extrusão.\n")
            return

        # 2. Solicitar valor numérico de distância ao usuário
        distance = self.get_distance_input()
        if distance is None or distance == 0:
            FreeCAD.Console.PrintMessage("Push/Pull: Operação cancelada.\n")
            return

        # 3. Executar o Push/Pull com lógica booleana (Pad/Pocket)
        self.execute_push_pull(doc, selected_obj, base_shape, distance, face_name)

    def get_distance_input(self, default_val=10.0):
        """Abre janela de diálogo para o usuário inserir a distância de extrusão em milímetros."""
        try:
            from PySide2 import QtWidgets
        except ImportError:
            try:
                from PySide6 import QtWidgets
            except ImportError:
                try:
                    from PySide import QtGui as QtWidgets
                except ImportError:
                    return default_val

        val, ok = QtWidgets.QInputDialog.getDouble(
            None,
            "Push/Pull - SketchPrint",
            "Distância de extrusão (mm):\n(Valores positivos = para fora / Valores negativos = para dentro)",
            default_val,
            -10000.0,
            10000.0,
            2
        )
        return val if ok else None

    def execute_push_pull(self, doc, base_obj, face_shape, distance, face_name=None):
        """Executa a extrusão e aplica fusão (Pad) ou corte (Pocket) com base no vetor de extrusão."""
        # Calcula vetor normal da face
        try:
            u_mid = (face_shape.ParameterRange[0] + face_shape.ParameterRange[1]) / 2.0
            v_mid = (face_shape.ParameterRange[2] + face_shape.ParameterRange[3]) / 2.0
            normal = face_shape.normalAt(u_mid, v_mid)
        except Exception:
            normal = FreeCAD.Vector(0, 0, 1)

        # Gera sólido de teste para verificar intersecção booleana com o sólido existente
        extrude_vector = normal * distance
        try:
            test_solid = face_shape.extrude(extrude_vector)
        except Exception as e:
            FreeCAD.Console.PrintError(f"PushPull: Falha ao gerar geometria de extrusão: {e}\n")
            return

        # Identifica sólidos existentes no documento
        existing_solids = []
        for obj in doc.Objects:
            if obj != base_obj and hasattr(obj, "Shape") and not obj.Shape.isNull():
                if obj.Shape.Solids:
                    existing_solids.append(obj)

        target_solid_obj = None
        is_inward = False

        for solid_obj in existing_solids:
            try:
                common_shape = solid_obj.Shape.common(test_solid)
                if common_shape and hasattr(common_shape, "Volume") and common_shape.Volume > 1e-3:
                    is_inward = True
                    target_solid_obj = solid_obj
                    break
            except Exception:
                pass

        if not target_solid_obj and existing_solids and distance < 0:
            target_solid_obj = existing_solids[0]

        # Criação do objeto de Extrusão no FreeCAD
        ext_obj = doc.addObject("Part::Extrusion", "PushPull_Extrusion")
        ext_obj.Base = base_obj
        ext_obj.DirMode = "Custom"
        ext_obj.Dir = normal
        ext_obj.LengthFwd = abs(distance) if distance > 0 else 0
        ext_obj.LengthRev = abs(distance) if distance < 0 else 0
        ext_obj.Solid = True

        doc.recompute()

        # Operações booleanas automáticas (Pad / Pocket)
        if target_solid_obj:
            if is_inward or distance < 0:
                # CORTE (Pocket / Subtração)
                cut_obj = doc.addObject("Part::Cut", "PushPull_Pocket")
                cut_obj.Base = target_solid_obj
                cut_obj.Tool = ext_obj

                target_solid_obj.ViewObject.Visibility = False
                ext_obj.ViewObject.Visibility = False
                FreeCAD.Console.PrintMessage(
                    f"PushPull: Corte booleano (Pocket) executado em '{target_solid_obj.Label}'.\n"
                )
            else:
                # ADIÇÃO (Pad / Fusão)
                fuse_obj = doc.addObject("Part::Fuse", "PushPull_Pad")
                fuse_obj.Base = target_solid_obj
                fuse_obj.Tool = ext_obj

                target_solid_obj.ViewObject.Visibility = False
                ext_obj.ViewObject.Visibility = False
                FreeCAD.Console.PrintMessage(
                    f"PushPull: Adição booleana de material (Pad) executada em '{target_solid_obj.Label}'.\n"
                )
        else:
            FreeCAD.Console.PrintMessage("PushPull: Novo sólido criado com sucesso.\n")

        doc.recompute()
        FreeCADGui.Selection.clearSelection()


# Registra o comando no FreeCADGui
FreeCADGui.addCommand("SketchPrint_PushPull", PushPullCommand())
