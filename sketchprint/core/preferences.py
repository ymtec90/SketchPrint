"""Preference wrapper around FreeCAD.ParamGet with headless in-memory fallback."""

from __future__ import annotations

from typing import Any, Dict

PREF_GROUP = "User parameter:BaseApp/Preferences/Mod/SketchPrint"

DEFAULT_PREFERENCES: Dict[str, Any] = {
    "snap_radius_px": 12.0,
    "from_point_dwell_ms": 300,
    "angle_snap_deg": 15.0,
    "decimal_separator": "auto",
    "mac_copy_modifier": "alt",
    "default_unit": "mm",
    "context_fade_opacity": 0.35,
    "navigation_preset": "freecad",
    "linear_deflection": 0.05,
    "angular_deflection": 10.0,
    "slicer_profile": "auto",
    "custom_slicer_path": "",
    "export_format": "3mf",
    "export_visible_only": True,
    "validate_manifold_before_export": True,
    "language": "auto",
}


class SketchPrintPreferences:
    """Typed access to SketchPrint preferences stored in FreeCAD ParamGet."""

    def __init__(self, param_group: str = PREF_GROUP) -> None:
        self._param_group = param_group
        self._memory_store: Dict[str, Any] = dict(DEFAULT_PREFERENCES)
        self._param = None
        try:
            import FreeCAD  # type: ignore

            if hasattr(FreeCAD, "ParamGet"):
                self._param = FreeCAD.ParamGet(param_group)
        except Exception:
            self._param = None

    def get_float(self, key: str, default: float | None = None) -> float:
        fallback = float(DEFAULT_PREFERENCES.get(key, 0.0) if default is None else default)
        if self._param is not None:
            return float(self._param.GetFloat(key, fallback))
        return float(self._memory_store.get(key, fallback))

    def set_float(self, key: str, value: float) -> None:
        val = float(value)
        self._memory_store[key] = val
        if self._param is not None:
            self._param.SetFloat(key, val)

    def get_int(self, key: str, default: int | None = None) -> int:
        fallback = int(DEFAULT_PREFERENCES.get(key, 0) if default is None else default)
        if self._param is not None:
            return int(self._param.GetInt(key, fallback))
        return int(self._memory_store.get(key, fallback))

    def set_int(self, key: str, value: int) -> None:
        val = int(value)
        self._memory_store[key] = val
        if self._param is not None:
            self._param.SetInt(key, val)

    def get_string(self, key: str, default: str | None = None) -> str:
        fallback = str(DEFAULT_PREFERENCES.get(key, "") if default is None else default)
        if self._param is not None:
            return str(self._param.GetString(key, fallback))
        return str(self._memory_store.get(key, fallback))

    def set_string(self, key: str, value: str) -> None:
        val = str(value)
        self._memory_store[key] = val
        if self._param is not None:
            self._param.SetString(key, val)

    def get_bool(self, key: str, default: bool | None = None) -> bool:
        fallback = bool(DEFAULT_PREFERENCES.get(key, False) if default is None else default)
        if self._param is not None:
            return bool(self._param.GetBool(key, fallback))
        return bool(self._memory_store.get(key, fallback))

    def set_bool(self, key: str, value: bool) -> None:
        val = bool(value)
        self._memory_store[key] = val
        if self._param is not None:
            self._param.SetBool(key, val)

    def reset_defaults(self) -> None:
        """Reset known preferences to their default values."""
        for key, value in DEFAULT_PREFERENCES.items():
            if isinstance(value, bool):
                self.set_bool(key, value)
            elif isinstance(value, int):
                self.set_int(key, value)
            elif isinstance(value, float):
                self.set_float(key, value)
            else:
                self.set_string(key, str(value))


_PREFERENCES_SINGLETON: SketchPrintPreferences | None = None


def get_preferences() -> SketchPrintPreferences:
    """Return the process-wide SketchPrintPreferences singleton."""
    global _PREFERENCES_SINGLETON
    if _PREFERENCES_SINGLETON is None:
        _PREFERENCES_SINGLETON = SketchPrintPreferences()
    return _PREFERENCES_SINGLETON
