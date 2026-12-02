"""FreeCAD SketchPrint Workbench - PrintExport v1.0 compatibility wrapper."""

import FreeCADGui

from sketchprint.tools.export_commands import ExportToSlicerCommand as PrintExportCommand

if hasattr(FreeCADGui, "addCommand") and "SketchPrint_PrintExport" not in FreeCADGui.listCommands():
    FreeCADGui.addCommand("SketchPrint_PrintExport", PrintExportCommand())

__all__ = ["PrintExportCommand"]
