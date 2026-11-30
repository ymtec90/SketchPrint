"""Headless unit parsing and locale-aware formatting helpers (zero GUI imports)."""

from __future__ import annotations

import math
import re
from typing import Dict, Tuple

# Exact conversion factors to millimeters (OpenCASCADE internal base unit)
LENGTH_TO_MM: Dict[str, float] = {
    "mm": 1.0,
    "cm": 10.0,
    "m": 1000.0,
    "km": 1_000_000.0,
    "um": 1e-3,
    "\u00b5m": 1e-3,
    "\u03bcm": 1e-3,
    "in": 25.4,
    '"': 25.4,
    "ft": 304.8,
    "'": 304.8,
    "yd": 914.4,
}

# Normalization map for FreeCAD.Units.Quantity
FREECAD_UNIT_ALIAS: Dict[str, str] = {
    '"': "in",
    "'": "ft",
    "\u00b5m": "um",
    "\u03bcm": "um",
}

_NUMBER_BODY = r"[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)"
_FRACTION_BODY = r"[+-]?\d+\s*/\s*\d+"
_MIXED_FRACTION_BODY = r"[+-]?\d+\s+\d+\s*/\s*\d+"
_COMPOUND_FT_IN_RE = re.compile(
    r"^\s*(?P<sign>[+-]?)\s*(?P<feet>(?:\d+(?:[.,]\d+)?))\s*'\s*"
    r"(?:(?P<inches>(?:\d+\s+\d+\s*/\s*\d+|\d+\s*/\s*\d+|\d+(?:[.,]\d+)?))\s*(?:\"|in)?)?\s*$",
    re.IGNORECASE,
)
_UNIT_SUFFIX_RE = re.compile(
    r"^\s*(?P<num>.+?)\s*(?P<unit>mm|cm|m|km|um|\u00b5m|\u03bcm|in|ft|yd|\"|')\s*$",
    re.IGNORECASE,
)
_ANGLE_SUFFIX_RE = re.compile(
    r"^\s*(?P<num>.+?)\s*(?P<unit>\u00b0|deg|rad)\s*$",
    re.IGNORECASE,
)
_SIMPLE_FLOAT_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
_MIXED_FRAC_RE = re.compile(r"^\s*(?P<sign>[+-]?)(?P<whole>\d+)\s+(?P<num>\d+)\s*/\s*(?P<den>\d+)\s*$")
_SIMPLE_FRAC_RE = re.compile(r"^\s*(?P<sign>[+-]?)(?P<num>\d+)\s*/\s*(?P<den>\d+)\s*$")


def _normalize_decimal(text: str, decimal_sep: str = "auto") -> str:
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Empty numeric expression")
    if decimal_sep == ",":
        if "." in cleaned and "," in cleaned:
            raise ValueError(f"Ambiguous decimal separators in {text!r}")
        cleaned = cleaned.replace(",", ".")
    elif decimal_sep == "auto":
        if "," in cleaned and "." not in cleaned:
            cleaned = cleaned.replace(",", ".")
        elif "," in cleaned and "." in cleaned:
            raise ValueError(f"Ambiguous decimal separators in {text!r}")
    return cleaned


def _parse_number_or_fraction(expr: str, decimal_sep: str = "auto") -> float:
    text = expr.strip()
    mixed = _MIXED_FRAC_RE.match(text)
    if mixed:
        sign = -1.0 if mixed.group("sign") == "-" else 1.0
        whole = int(mixed.group("whole"))
        num = int(mixed.group("num"))
        den = int(mixed.group("den"))
        if den == 0:
            raise ValueError("Division by zero in fraction")
        value = sign * (whole + num / den)
    else:
        frac = _SIMPLE_FRAC_RE.match(text)
        if frac:
            sign = -1.0 if frac.group("sign") == "-" else 1.0
            num = int(frac.group("num"))
            den = int(frac.group("den"))
            if den == 0:
                raise ValueError("Division by zero in fraction")
            value = sign * (num / den)
        else:
            norm = _normalize_decimal(text, decimal_sep=decimal_sep)
            if not _SIMPLE_FLOAT_RE.match(norm):
                raise ValueError(f"Invalid numeric value: {expr!r}")
            value = float(norm)

    if not math.isfinite(value):
        raise ValueError(f"Non-finite value: {expr!r}")
    return value


def _quantity_to_mm(value: float, unit_key: str) -> float:
    """Convert scalar value + canonical unit key to mm, using FreeCAD.Units when available."""
    fc_unit = FREECAD_UNIT_ALIAS.get(unit_key, unit_key)
    try:
        import FreeCAD  # type: ignore

        units_mod = getattr(FreeCAD, "Units", None)
        if units_mod is not None and hasattr(units_mod, "Quantity"):
            q = units_mod.Quantity(f"{value:.15g} {fc_unit}")
            return float(q.getValueAs("mm"))
    except Exception:
        pass
    return float(value) * LENGTH_TO_MM[unit_key]


def parse_length_to_mm(
    expr: str,
    default_unit: str = "mm",
    decimal_sep: str = "auto",
) -> Tuple[float, bool]:
    """Parse a length expression into (millimeters, unit_explicit)."""
    if not isinstance(expr, str) or not expr.strip():
        raise ValueError("Empty length expression")

    raw = expr.strip()
    default_key = default_unit.lower()
    if default_key not in LENGTH_TO_MM:
        raise ValueError(f"Unsupported default unit: {default_unit!r}")

    # 1. Compound feet + inches, e.g., 1' 6", -2' 3 1/2", 1'6"
    comp = _COMPOUND_FT_IN_RE.match(raw)
    if comp:
        sign = -1.0 if comp.group("sign") == "-" else 1.0
        feet = _parse_number_or_fraction(comp.group("feet"), decimal_sep=decimal_sep)
        inches_str = comp.group("inches")
        inches = _parse_number_or_fraction(inches_str, decimal_sep=decimal_sep) if inches_str else 0.0
        total_mm = sign * (_quantity_to_mm(feet, "ft") + _quantity_to_mm(inches, "in"))
        return total_mm, True

    # 2. Number/fraction + explicit unit suffix
    unit_match = _UNIT_SUFFIX_RE.match(raw)
    if unit_match:
        num_str = unit_match.group("num")
        unit_key = unit_match.group("unit").lower()
        val = _parse_number_or_fraction(num_str, decimal_sep=decimal_sep)
        return _quantity_to_mm(val, unit_key), True

    # 3. Bare scalar or fraction using default_unit
    val = _parse_number_or_fraction(raw, decimal_sep=decimal_sep)
    return _quantity_to_mm(val, default_key), False


def parse_angle_to_deg(expr: str, decimal_sep: str = "auto") -> Tuple[float, bool]:
    """Parse an angle expression into (degrees, unit_explicit)."""
    if not isinstance(expr, str) or not expr.strip():
        raise ValueError("Empty angle expression")

    raw = expr.strip()
    match = _ANGLE_SUFFIX_RE.match(raw)
    if match:
        val = _parse_number_or_fraction(match.group("num"), decimal_sep=decimal_sep)
        unit = match.group("unit").lower()
        if unit == "rad":
            return math.degrees(val), True
        return val, True

    val = _parse_number_or_fraction(raw, decimal_sep=decimal_sep)
    return val, False


def get_document_length_unit() -> str:
    """Return the active FreeCAD document unit abbreviation, defaulting to 'mm'."""
    try:
        import FreeCAD  # type: ignore

        units_mod = getattr(FreeCAD, "Units", None)
        if units_mod is not None and hasattr(units_mod, "getSchema"):
            schema = units_mod.getSchema()
            # 0=Standard(mm), 1=MKS(m), 2=US(in), 3=ImperialDecimal(in), 4=BuildingEuro(cm), 5=BuildingUS(ft)
            schema_map = {0: "mm", 1: "m", 2: "in", 3: "in", 4: "cm", 5: "ft"}
            return schema_map.get(schema, "mm")
    except Exception:
        pass
    return "mm"


def format_length(
    mm_value: float,
    unit: str | None = None,
    precision: int = 2,
    decimal_sep: str = ".",
) -> str:
    """Format a length in millimeters into the requested unit string."""
    target = (unit or get_document_length_unit()).lower()
    if target not in LENGTH_TO_MM:
        target = "mm"
    scaled = float(mm_value) / LENGTH_TO_MM[target]
    if abs(scaled) < 10 ** (-(precision + 2)):
        scaled = 0.0
    formatted = f"{scaled:.{precision}f}"
    if decimal_sep == ",":
        formatted = formatted.replace(".", ",")
    return f"{formatted} {target}"


def format_angle(deg_value: float, precision: int = 1, decimal_sep: str = ".") -> str:
    """Format an angle in degrees."""
    val = 0.0 if abs(deg_value) < 10 ** (-(precision + 2)) else float(deg_value)
    formatted = f"{val:.{precision}f}"
    if decimal_sep == ",":
        formatted = formatted.replace(".", ",")
    return f"{formatted}\u00b0"
