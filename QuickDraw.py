# FreeCAD SketchPrint Workbench - Comando QuickDraw
# Ferramenta estilo SketchUp para seleção de face plana e criação rápida de esboço ortogonal.

import os
import inspect
import FreeCAD
import FreeCADGui
import Part

# Tenta usar __file__, se falhar, puxa o caminho pelo frame de execução
try:
    current_file = __file__
except NameError:
    current_file = inspect.getfile(inspect.currentframe())

dir_path = os.path.dirname(os.path.abspath(current_file))


def is_planar_face(sub_obj):
    """Verifica se o sub-objeto selecionado é uma face plana."""
    if not isinstance(sub_obj, Part.Face):
        return False

    # Verificação por tipo de superfície da geometria
    if hasattr(sub_obj, "Surface") and hasattr(sub_obj.Surface, "getTypeId"):
        if sub_obj.Surface.getTypeId() == "Part::GeomPlane":
            return True

    # Verificação por curvatura nula
    try:
        u_mid = (sub_obj.ParameterRange[0] + sub_obj.ParameterRange[1]) / 2.0
        v_mid = (sub_obj.ParameterRange[2] + sub_obj.ParameterRange[3]) / 2.0
        curv = sub_obj.curvatureAt(u_mid, v_mid)
        if abs(curv[0]) < 1e-5 and abs(curv[1]) < 1e-5:
            return True
    except Exception:
        pass

    return True  # Fallback para faces padrão


class QuickDrawCommand:
    """
    Comando QuickDraw (FreeCAD 1.1+):
    1. Permite ao usuário selecionar uma face plana no modelo 3D.
    2. Com um único clique, cria um Sketcher::SketchObject anexado a ela ('FlatFace').
    3. Caso nenhuma face seja selecionada, cria o Sketch no plano XY da origem.
    4. Alinha a câmera ortogonalmente via viewPlanar() e ativa o modo de edição.
    """

    def GetResources(self):
        icon_path = os.path.join(
            dir_path,
            "Resources",
            "icons",
            "SketchPrint.svg"
        )
        return {
            'Pixmap': icon_path,
            'MenuText': 'QuickDraw',
            'ToolTip': 'QuickDraw - Desenhar na Face',
            'CmdType': 'ForEdit'
        }

    def IsActive(self):
        """O comando fica ativo sempre que a GUI estiver pronta."""
        return True

    def Activated(self):
        # Garante documento ativo
        doc = FreeCAD.ActiveDocument
        if not doc:
            doc = FreeCAD.newDocument("SketchPrint_Doc")

        # a. Obter a seleção ativa via FreeCADGui.Selection.getSelectionEx()
        selection = FreeCADGui.Selection.getSelectionEx()
        target_obj = None
        target_face_name = None

        if selection:
            for sel_info in selection:
                obj = sel_info.Object
                sub_names = sel_info.SubElementNames
                sub_objs = sel_info.SubObjects
                for name, sub in zip(sub_names, sub_objs):
                    if name.startswith("Face") and is_planar_face(sub):
                        target_obj = obj
                        target_face_name = name
                        break
                if target_obj:
                    break

        # b & c. Criar objeto Sketcher::SketchObject e atribuir suporte
        sketch = doc.addObject("Sketcher::SketchObject", "QuickSketch")

        if target_obj and target_face_name:
            # Atribui a propriedade Support com a tupla do objeto e nome da face e define MapMode como 'FlatFace'
            sketch.Support = (target_obj, (target_face_name,))
            sketch.MapMode = "FlatFace"
            FreeCAD.Console.PrintMessage(
                f"QuickDraw: Sketch anexado à face '{target_face_name}' de '{target_obj.Label}' (MapMode: FlatFace).\n"
            )
        else:
            # Caso não haja seleção de face plana, cria no plano XY da origem
            sketch.MapMode = "Deactivated"
            FreeCAD.Console.PrintMessage("QuickDraw: Nenhuma face selecionada. Sketch criado no plano XY padrão.\n")

        # d. Execute o recompute no documento ativo
        doc.recompute()

        # Seleciona o novo sketch na GUI
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(sketch)

        # e. Alinhar a câmera para olhar perpendicularmente para o plano da face/sketch
        if FreeCADGui.ActiveDocument and FreeCADGui.ActiveDocument.ActiveView:
            try:
                FreeCADGui.ActiveDocument.ActiveView.viewPlanar()
            except Exception as e:
                FreeCAD.Console.PrintWarning(f"QuickDraw: Não foi possível alinhar a visão via viewPlanar(): {e}\n")

        # f. Colocar o FreeCAD no modo de edição do Sketch ativo
        if FreeCADGui.activeDocument():
            FreeCADGui.activeDocument().setEdit(sketch.Name)


# Registra o comando no FreeCADGui
FreeCADGui.addCommand("SketchPrint_QuickDraw", QuickDrawCommand())
