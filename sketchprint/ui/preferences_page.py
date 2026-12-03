"""Preferences data model & lazy PySide6 dialog for SketchPrint v2.0 (headless-safe core)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from sketchprint import QT_TRANSLATE_NOOP, get_icon_path, translate
from sketchprint.core.preferences import SketchPrintPreferences, get_preferences


@dataclass
class PreferencesSnapshot:
    slicer_profile: str = "auto"
    custom_slicer_path: str = ""
    export_format: str = "3mf"
    linear_deflection: float = 0.05
    angular_deflection: float = 10.0
    validate_manifold_before_export: bool = True
    export_visible_only: bool = True
    navigation_preset: str = "freecad"
    language: str = "auto"


def load_preferences_snapshot(
    prefs: Optional[SketchPrintPreferences] = None,
) -> PreferencesSnapshot:
    p = prefs or get_preferences()
    return PreferencesSnapshot(
        slicer_profile=p.get_string("slicer_profile", "auto"),
        custom_slicer_path=p.get_string("custom_slicer_path", ""),
        export_format=p.get_string("export_format", "3mf"),
        linear_deflection=p.get_float("linear_deflection", 0.05),
        angular_deflection=p.get_float("angular_deflection", 10.0),
        validate_manifold_before_export=p.get_bool("validate_manifold_before_export", True),
        export_visible_only=p.get_bool("export_visible_only", True),
        navigation_preset=p.get_string("navigation_preset", "freecad"),
        language=p.get_string("language", "auto"),
    )


def save_preferences_snapshot(
    snap: PreferencesSnapshot,
    prefs: Optional[SketchPrintPreferences] = None,
) -> None:
    p = prefs or get_preferences()
    p.set_string("slicer_profile", str(snap.slicer_profile or "auto"))
    p.set_string("custom_slicer_path", str(snap.custom_slicer_path or ""))
    p.set_string("export_format", str(snap.export_format or "3mf"))
    p.set_float("linear_deflection", max(0.005, float(snap.linear_deflection)))
    p.set_float("angular_deflection", max(1.0, float(snap.angular_deflection)))
    p.set_bool("validate_manifold_before_export", bool(snap.validate_manifold_before_export))
    p.set_bool("export_visible_only", bool(snap.export_visible_only))
    p.set_string("navigation_preset", str(snap.navigation_preset or "freecad"))
    p.set_string("language", str(snap.language or "auto"))


class SketchPrintPreferencesDialog:
    """Lazy PySide6 modal dialog editing SketchPrintPreferences."""

    def __init__(self, parent: Any = None, prefs: Optional[SketchPrintPreferences] = None) -> None:
        from PySide6 import QtWidgets  # type: ignore

        self._prefs = prefs or get_preferences()
        self.dialog = QtWidgets.QDialog(parent)
        self.dialog.setWindowTitle(translate("SketchPrint", "SketchPrint Preferences"))
        self.dialog.setMinimumWidth(420)

        snap = load_preferences_snapshot(self._prefs)
        layout = QtWidgets.QFormLayout(self.dialog)

        self.slicer_combo = QtWidgets.QComboBox()
        for pid in ("auto", "orcaslicer", "prusaslicer", "bambustudio", "cura", "custom"):
            self.slicer_combo.addItem(pid)
        self.slicer_combo.setCurrentText(snap.slicer_profile)
        layout.addRow(translate("SketchPrint", "Slicer Profile"), self.slicer_combo)

        self.custom_edit = QtWidgets.QLineEdit(snap.custom_slicer_path)
        layout.addRow(translate("SketchPrint", "Custom Slicer Path"), self.custom_edit)

        self.format_combo = QtWidgets.QComboBox()
        for fmt in ("3mf", "stl", "step"):
            self.format_combo.addItem(fmt.upper(), fmt)
        idx = self.format_combo.findData(snap.export_format.lower())
        if idx >= 0:
            self.format_combo.setCurrentIndex(idx)
        layout.addRow(translate("SketchPrint", "Default Export Format"), self.format_combo)

        self.lin_spin = QtWidgets.QDoubleSpinBox()
        self.lin_spin.setRange(0.005, 1.0)
        self.lin_spin.setSingleStep(0.01)
        self.lin_spin.setDecimals(3)
        self.lin_spin.setValue(snap.linear_deflection)
        layout.addRow(translate("SketchPrint", "Linear Deflection (mm)"), self.lin_spin)

        self.ang_spin = QtWidgets.QDoubleSpinBox()
        self.ang_spin.setRange(1.0, 45.0)
        self.ang_spin.setSingleStep(1.0)
        self.ang_spin.setDecimals(1)
        self.ang_spin.setValue(snap.angular_deflection)
        layout.addRow(translate("SketchPrint", "Angular Deflection (deg)"), self.ang_spin)

        self.manifold_chk = QtWidgets.QCheckBox()
        self.manifold_chk.setChecked(snap.validate_manifold_before_export)
        layout.addRow(translate("SketchPrint", "Validate Manifold Before Export"), self.manifold_chk)

        self.visible_chk = QtWidgets.QCheckBox()
        self.visible_chk.setChecked(snap.export_visible_only)
        layout.addRow(translate("SketchPrint", "Export Visible Tags Only"), self.visible_chk)

        self.nav_combo = QtWidgets.QComboBox()
        self.nav_combo.addItem(translate("SketchPrint", "FreeCAD Default"), "freecad")
        self.nav_combo.addItem(
            translate(
                "SketchPrint",
                "SketchUp Navigation (Middle Orbit / Shift+Middle Pan / Wheel Zoom)",
            ),
            "sketchup",
        )
        nidx = self.nav_combo.findData(snap.navigation_preset.lower())
        if nidx >= 0:
            self.nav_combo.setCurrentIndex(nidx)
        layout.addRow(translate("SketchPrint", "Navigation Preset"), self.nav_combo)

        self.lang_combo = QtWidgets.QComboBox()
        for loc in ("auto", "pt_BR", "en_US"):
            self.lang_combo.addItem(loc)
        self.lang_combo.setCurrentText(snap.language)
        layout.addRow(translate("SketchPrint", "Language"), self.lang_combo)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.dialog.reject)
        layout.addRow(buttons)

    def _on_accept(self) -> None:
        snap = PreferencesSnapshot(
            slicer_profile=self.slicer_combo.currentText(),
            custom_slicer_path=self.custom_edit.text().strip(),
            export_format=str(self.format_combo.currentData() or "3mf"),
            linear_deflection=float(self.lin_spin.value()),
            angular_deflection=float(self.ang_spin.value()),
            validate_manifold_before_export=self.manifold_chk.isChecked(),
            export_visible_only=self.visible_chk.isChecked(),
            navigation_preset=str(self.nav_combo.currentData() or "freecad"),
            language=self.lang_combo.currentText(),
        )
        save_preferences_snapshot(snap, self._prefs)
        try:
            from sketchprint.workbench_controller import get_workbench_controller

            get_workbench_controller().set_navigation_preset(snap.navigation_preset)
        except Exception:
            pass
        self.dialog.accept()

    def exec(self) -> int:
        return int(self.dialog.exec())


class PreferencesCommand:
    """Open the SketchPrint Preferences dialog."""

    def GetResources(self) -> dict[str, str]:
        return {
            "Pixmap": get_icon_path("SP_Preferences.svg"),
            "MenuText": QT_TRANSLATE_NOOP("SketchPrint", "SketchPrint Preferences"),
            "ToolTip": QT_TRANSLATE_NOOP(
                "SketchPrint",
                "Configure slicer, tessellation, SketchUp navigation preset, and language",
            ),
            "CmdType": "ForEdit",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        import FreeCADGui  # type: ignore

        mw = FreeCADGui.getMainWindow() if hasattr(FreeCADGui, "getMainWindow") else None
        dlg = SketchPrintPreferencesDialog(parent=mw)
        dlg.exec()
