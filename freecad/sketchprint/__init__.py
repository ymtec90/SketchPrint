"""PEP 420 FreeCAD Workbench Starter Kit entry module for SketchPrint v2.0."""

from __future__ import annotations

import pathlib

from sketchprint import __author__, __version__

ADDON_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent

try:
    import FreeCAD  # type: ignore

    if hasattr(FreeCAD, "Console"):
        FreeCAD.Console.PrintLog(
            f"SketchPrint v{__version__}: module loaded ({ADDON_ROOT}).\n"
        )
except Exception:
    pass

__all__ = ["ADDON_ROOT", "__author__", "__version__"]
