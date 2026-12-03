"""Dockable PySide6 Tags / Layers management panel (RF-021)."""

from __future__ import annotations

from typing import Any, Optional

from sketchprint import get_icon_path
from sketchprint.objects.tag_manager import TagManager


class TagsPanel:
    """Dockable PySide6 Tags panel synced with TagManager."""

    icon_name = "SP_Panel_Tags.svg"

    def __init__(self, tag_manager: Optional[TagManager] = None, parent: Any = None) -> None:
        self.tag_manager = tag_manager or TagManager()
        self.dock: Any = None
        self._list_widget: Any = None
        self._doc: Any = None

        try:
            from PySide6 import QtGui, QtWidgets  # type: ignore

            if QtWidgets.QApplication.instance() is None:
                return
            dock = QtWidgets.QDockWidget("Tags", parent)
            dock.setObjectName("SketchPrint_TagsDock")
            icon_path = get_icon_path(self.icon_name)
            if icon_path:
                dock.setWindowIcon(QtGui.QIcon(icon_path))
            body = QtWidgets.QWidget(dock)
            vbox = QtWidgets.QVBoxLayout(body)
            self._list_widget = QtWidgets.QListWidget(body)
            self._list_widget.itemChanged.connect(self._on_item_changed)
            vbox.addWidget(self._list_widget)
            dock.setWidget(body)
            self.dock = dock
        except Exception:
            self.dock = None

    def refresh(self, doc: Any) -> None:
        self._doc = doc
        if self._list_widget is None or doc is None:
            return
        from PySide6 import QtCore, QtWidgets  # type: ignore

        self._list_widget.blockSignals(True)
        self._list_widget.clear()
        for info in self.tag_manager.list_tags(doc):
            item = QtWidgets.QListWidgetItem(info.name)
            item.setFlags(item.flags() | QtCore.Qt.ItemIsUserCheckable)
            item.setCheckState(QtCore.Qt.Checked if info.visible else QtCore.Qt.Unchecked)
            self._list_widget.addItem(item)
        self._list_widget.blockSignals(False)

    def _on_item_changed(self, item: Any) -> None:
        if self._doc is None or item is None:
            return
        from PySide6 import QtCore  # type: ignore

        vis = item.checkState() == QtCore.Qt.Checked
        self.tag_manager.set_tag_visibility(self._doc, item.text(), vis)
