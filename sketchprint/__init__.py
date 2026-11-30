"""SketchPrint v2.0 package initialization and headless-safe helpers."""

from __future__ import annotations

import pathlib

__version__ = "2.0.0-dev"
__author__ = "ymtec90"

ADDON_DIR = pathlib.Path(__file__).resolve().parent.parent


def get_icon_path(icon_name: str = "SketchPrint.svg") -> str:
    """Return the absolute path to an icon under Resources/icons, or empty string."""
    try:
        path = ADDON_DIR / "Resources" / "icons" / icon_name
        if path.is_file():
            return str(path)
    except OSError:
        pass
    return ""


def QT_TRANSLATE_NOOP(context: str, text: str) -> str:
    """No-op marker compatible with Qt Linguist for static translation extraction."""
    return text


def translate(context: str, text: str) -> str:
    """Translate text via FreeCAD.Qt.translate when available, else return text."""
    try:
        import FreeCAD  # type: ignore

        qt = getattr(FreeCAD, "Qt", None)
        if qt is not None and hasattr(qt, "translate"):
            return qt.translate(context, text)
    except Exception:
        pass
    return text
