"""Dockable PySide6 Materials palette panel (RF-022)."""

from __future__ import annotations

from typing import Any, Callable, Optional

from sketchprint import get_icon_path
from sketchprint.tools.paint_tool import MATERIAL_PRESETS


class MaterialsPanel:
    """Dockable PySide6 Materials palette wrapping MATERIAL_PRESETS."""

    icon_name = "SP_Panel_Materials.svg"

    def __init__(
        self,
        on_material_selected: Optional[Callable[[str], None]] = None,
        parent: Any = None,
    ) -> None:
        self._on_material_selected = on_material_selected
        self.dock: Any = None
        self._list_widget: Any = None

        try:
            from PySide6 import QtGui, QtWidgets  # type: ignore

            if QtWidgets.QApplication.instance() is None:
                return
            dock = QtWidgets.QDockWidget("Materiais", parent)
            dock.setObjectName("SketchPrint_MaterialsDock")
            icon_path = get_icon_path(self.icon_name)
            if icon_path:
                dock.setWindowIcon(QtGui.QIcon(icon_path))
            body = QtWidgets.QWidget(dock)
            vbox = QtWidgets.QVBoxLayout(body)
            lw = QtWidgets.QListWidget(body)
            for key, meta in MATERIAL_PRESETS.items():
                item = QtWidgets.QListWidgetItem(f"{key} ({meta['category']})")
                item.setData(256, key)
                item.setIcon(self._make_swatch(QtGui, meta["hex"]))
                lw.addItem(item)
            lw.itemClicked.connect(self._on_item_clicked)
            vbox.addWidget(lw)
            dock.setWidget(body)
            self._list_widget = lw
            self.dock = dock
        except Exception:
            self.dock = None

    @staticmethod
    def _make_swatch(qt_gui: Any, hex_color: str) -> Any:
        pm = qt_gui.QPixmap(16, 16)
        pm.fill(qt_gui.QColor(hex_color))
        return qt_gui.QIcon(pm)

    def _on_item_clicked(self, item: Any) -> None:
        if item is None or self._on_material_selected is None:
            return
        key = item.data(256)
        if key:
            self._on_material_selected(str(key))
