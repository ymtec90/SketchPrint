"""FreeCAD SketchPrint Workbench - QuickDraw v1.0 compatibility wrapper (RF-024)."""

import FreeCADGui

from sketchprint.tools.quick_sketch_bridge import (
    QuickSketchCommand,
    create_quick_sketch,
    get_icon_path,
    is_planar_face,
)


class QuickDrawCommand(QuickSketchCommand):
    """v1.0 QuickDraw command alias backed by RF-024 QuickSketch bridge."""

    def GetResources(self):
        return {
            "Pixmap": get_icon_path("QuickDraw.svg"),
            "MenuText": "QuickDraw",
            "ToolTip": "QuickDraw - Desenhar na Face",
            "CmdType": "ForEdit",
        }


if hasattr(FreeCADGui, "addCommand") and "SketchPrint_QuickDraw" not in FreeCADGui.listCommands():
    FreeCADGui.addCommand("SketchPrint_QuickDraw", QuickDrawCommand())

__all__ = ["QuickDrawCommand", "create_quick_sketch", "is_planar_face"]
