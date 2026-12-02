"""FreeCAD SketchPrint Workbench GUI initialization shim delegating to freecad.sketchprint.init_gui."""

import pkgutil

import freecad

freecad.__path__ = pkgutil.extend_path(freecad.__path__, "freecad")

from freecad.sketchprint.init_gui import SketchPrintWorkbench  # noqa: E402

__all__ = ["SketchPrintWorkbench"]
