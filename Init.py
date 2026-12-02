"""FreeCAD SketchPrint Workbench console/headless initialization shim."""

import pkgutil

import freecad

freecad.__path__ = pkgutil.extend_path(freecad.__path__, "freecad")

import freecad.sketchprint  # noqa: E402, F401
