"""Value Control Box (VCB) status-bar widget (PRD Section 5.3 & 7.1)."""

from __future__ import annotations

from typing import Any, Callable, Optional


class VCBWidget:
    """Zero-click VCB controller wrapping a PySide6 QWidget when GUI is active."""

    def __init__(
        self,
        on_commit: Optional[Callable[[str], None]] = None,
        parent: Any = None,
    ) -> None:
        self._on_commit = on_commit
        self._label_text: str = "Medida:"
        self._buffer: str = ""
        self._display_value: str = ""
        self._error_message: str = ""

        self._widget: Any = None
        self._label_widget: Any = None
        self._edit_widget: Any = None
        self._init_qt(parent)

    def _init_qt(self, parent: Any) -> None:
        try:
            from PySide6 import QtCore, QtWidgets  # type: ignore

            app = QtWidgets.QApplication.instance()
            if app is None:
                return

            container = QtWidgets.QWidget(parent)
            container.setObjectName("SketchPrint_VCBWidget")
            layout = QtWidgets.QHBoxLayout(container)
            layout.setContentsMargins(6, 1, 6, 1)
            layout.setSpacing(6)

            lbl = QtWidgets.QLabel(self._label_text, container)
            edit = QtWidgets.QLineEdit(container)
            edit.setObjectName("SketchPrint_VCBInput")
            edit.setFixedWidth(150)
            edit.setAlignment(QtCore.Qt.AlignRight)
            edit.setPlaceholderText("0.0 mm")
            edit.setFocusPolicy(QtCore.Qt.ClickFocus)
            edit.returnPressed.connect(self._on_qt_return_pressed)

            layout.addWidget(lbl)
            layout.addWidget(edit)

            self._widget = container
            self._label_widget = lbl
            self._edit_widget = edit
        except Exception:
            self._widget = None
            self._label_widget = None
            self._edit_widget = None

    def _on_qt_return_pressed(self) -> None:
        if self._edit_widget is not None:
            self._buffer = self._edit_widget.text()
        self.commit()

    @property
    def qt_widget(self) -> Any:
        return self._widget

    def set_label(self, text: str) -> None:
        self._label_text = str(text)
        if self._label_widget is not None:
            self._label_widget.setText(self._label_text)

    def get_label(self) -> str:
        return self._label_text

    def set_display_value(self, text: str) -> None:
        self._display_value = str(text)
        if self._edit_widget is not None and not self._buffer:
            self._edit_widget.setText(self._display_value)

    def feed_char(self, ch: str) -> str:
        self._error_message = ""
        self._buffer += ch
        if self._edit_widget is not None:
            self._edit_widget.setStyleSheet("border: 1px solid #1E88E5;")
            self._edit_widget.setText(self._buffer)
        return self._buffer

    def backspace(self) -> str:
        self._buffer = self._buffer[:-1]
        if self._edit_widget is not None:
            self._edit_widget.setText(self._buffer if self._buffer else self._display_value)
            if not self._buffer:
                self._edit_widget.setStyleSheet("")
        return self._buffer

    def clear_buffer(self) -> None:
        self._buffer = ""
        self._error_message = ""
        if self._edit_widget is not None:
            self._edit_widget.setStyleSheet("")
            self._edit_widget.setText(self._display_value)

    def get_buffer(self) -> str:
        return self._buffer

    def has_buffer(self) -> bool:
        return bool(self._buffer)

    def show_error(self, msg: str) -> None:
        self._error_message = str(msg)
        if self._edit_widget is not None:
            self._edit_widget.setStyleSheet("border: 1px solid #E53935;")
            self._edit_widget.setToolTip(self._error_message)

    def commit(self) -> str:
        value = self._buffer
        if value and self._on_commit is not None:
            self._on_commit(value)
        return value

    def attach_to_status_bar(self, main_window: Any) -> bool:
        if main_window is None or self._widget is None:
            return False
        sb = main_window.statusBar() if hasattr(main_window, "statusBar") else None
        if sb is None:
            return False
        sb.addPermanentWidget(self._widget)
        self._widget.show()
        return True

    def detach_from_status_bar(self, main_window: Any) -> None:
        if main_window is None or self._widget is None:
            return
        sb = main_window.statusBar() if hasattr(main_window, "statusBar") else None
        if sb is not None:
            try:
                sb.removeWidget(self._widget)
            except Exception:
                pass
        self._widget.hide()
