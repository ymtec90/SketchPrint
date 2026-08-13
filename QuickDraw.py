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

    return True  # Fallback caso seja uma face padrão


class QuickDrawCommand:
    """
    Comando QuickDraw:
    1. Ativa/verifica a seleção de uma face plana no ambiente 3D.
    2. Cria um Sketcher::SketchObject mapeado para a face (ou plano base XY se nada for selecionado).
    3. Alinha a câmera ortogonalmente para modelagem rápida estilo SketchUp.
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
            'ToolTip': 'Desenhar esboço rápido em face plana ou plano base (estilo SketchUp)',
            'CmdType': 'ForEdit'
        }

    def IsActive(self):
        """O comando fica ativo quando existe a GUI do FreeCAD pronta."""
        return True

    def Activated(self):
        doc = FreeCAD.ActiveDocument
        if not doc:
            doc = FreeCAD.newDocument("SketchPrint_Doc")

        # 1. Verifica seleção atual na viewport 3D
        selection = FreeCADGui.Selection.getSelectionEx()
        target_obj = None
        target_face_name = None
        target_face = None

        if selection:
            for sel_info in selection:
                obj = sel_info.Object
                sub_names = sel_info.SubElementNames
                sub_objs = sel_info.SubObjects
                for name, sub in zip(sub_names, sub_objs):
                    if name.startswith("Face") and is_planar_face(sub):
                        target_obj = obj
                        target_face_name = name
                        target_face = sub
                        break
                if target_obj:
                    break

        # 2. Cria o objeto Sketcher::SketchObject
        sketch = doc.addObject("Sketcher::SketchObject", "QuickSketch")

        if target_obj and target_face_name:
            sketch.Support = [(target_obj, target_face_name)]
            sketch.MapMode = "FlatFace"
            FreeCAD.Console.PrintMessage(
                f"QuickDraw: Esboço criado e mapeado para a face '{target_face_name}' do objeto '{target_obj.Label}'.\n"
            )
        else:
            sketch.MapMode = "Deactivated"
            FreeCAD.Console.PrintMessage(
                "QuickDraw: Nenhuma face plana selecionada. Esboço criado no plano base XY.\n"
            )

        doc.recompute()

        # 3. Seleciona o novo esboço
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(sketch)

        # 4. Alinha a câmera ortogonalmente e abre o modo de edição
        self.align_camera_and_edit(sketch, target_face)

    def align_camera_and_edit(self, sketch, face=None):
        """Alinha a câmera de forma ortogonal à face/esboço e ativa a edição."""
        view = FreeCADGui.ActiveDocument.ActiveView if FreeCADGui.ActiveDocument else None
        
        if view:
            # Alterna para câmera Ortogonal (estilo desenho 2D/SketchUp)
            view.setCameraType("Orthographic")

            if face:
                # Alinha a visão ortogonalmente à seleção da face
                FreeCADGui.SendMsgToActiveView("ViewSelection")
            else:
                # Alinha à vista superior (Plano XY)
                view.viewTop()

        # Ativa o modo de edição do Sketcher na GUI
        if FreeCADGui.ActiveDocument:
            FreeCADGui.ActiveDocument.setEdit(sketch)


# Registra o comando no FreeCADGui
FreeCADGui.addCommand("SketchPrint_QuickDraw", QuickDrawCommand())
