"""Formal Value Control Box (VCB) parser for SketchPrint (headless, zero GUI imports)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple

from sketchprint.core.units_helper import (
    _normalize_decimal,
    parse_angle_to_deg,
    parse_length_to_mm,
)


class VCBParseError(ValueError):
    """Raised when VCB input cannot be parsed under the formal grammar."""


class VCBKind(Enum):
    LENGTH = "length"
    PAIR_2D = "pair_2d"
    ANGLE = "angle"
    SIDES = "sides"
    ARRAY_MULTIPLY = "array_multiply"
    ARRAY_DIVIDE = "array_divide"
    SCALE = "scale"
    SCALE_ABSOLUTE = "scale_absolute"
    RADIUS = "radius"


@dataclass(frozen=True)
class VCBValue:
    kind: VCBKind
    raw: str
    value: Optional[float] = None
    values: Optional[Tuple[Optional[float], ...]] = None
    count: Optional[int] = None
    unit_explicit: bool = False


_VALID_MODES = {None, "length", "pair_2d", "angle", "sides", "array", "scale", "arc"}

_ARRAY_MUL_PREFIX_RE = re.compile(r"^\s*[*xX]\s*([^\s]+)\s*$")
_ARRAY_MUL_SUFFIX_RE = re.compile(r"^\s*([^\s*xX]+)\s*[*xX]\s*$")
_ARRAY_DIV_PREFIX_RE = re.compile(r"^\s*/\s*([^\s]+)\s*$")
_ARRAY_DIV_SUFFIX_RE = re.compile(r"^\s*([^\s/]+)\s*/\s*$")
_SIDES_RE = re.compile(r"^\s*([^\s]+?)\s*[sS]\s*$")
_ARC_RADIUS_RE = re.compile(r"^\s*(.+?)\s*[rR]\s*$")
_HAS_ANGLE_UNIT_RE = re.compile(r"(?:\u00b0|deg|rad)\s*$", re.IGNORECASE)
_HAS_LENGTH_UNIT_RE = re.compile(r"(?:mm|cm|km|um|\u00b5m|\u03bcm|in|ft|yd|m|\"|')\s*$", re.IGNORECASE)


def _parse_positive_int(token: str, kind_label: str, min_val: int = 1) -> int:
    cleaned = token.strip()
    if not re.fullmatch(r"[+-]?\d+", cleaned):
        raise VCBParseError(f"{kind_label} requires an integer >= {min_val}, got {token!r}")
    val = int(cleaned)
    if val < min_val:
        raise VCBParseError(f"{kind_label} requires an integer >= {min_val}, got {val}")
    return val


def _should_split_comma_as_pair(raw: str, expected_mode: Optional[str], decimal_sep: str) -> bool:
    if "," not in raw:
        return False
    if expected_mode in ("pair_2d", "scale"):
        return True
    if decimal_sep == ".":
        return True
    if decimal_sep == ",":
        return False
    # decimal_sep == "auto": split comma if non-ambiguous pair syntax
    if raw.count(",") > 1:
        return True
    left, right = raw.split(",", 1)
    if left == "" or right == "":
        return True
    if left.endswith(" ") or right.startswith(" "):
        return True
    if "." in left or "." in right:
        return True
    if _HAS_LENGTH_UNIT_RE.search(left) or _HAS_LENGTH_UNIT_RE.search(right):
        return True
    return False


def _parse_scale(raw: str, decimal_sep: str, default_unit: str) -> VCBValue:
    if ";" in raw or ("," in raw and _should_split_comma_as_pair(raw, "scale", decimal_sep)):
        sep = ";" if ";" in raw else ","
        parts = [p.strip() for p in raw.split(sep)]
        if len(parts) not in (2, 3) or any(not p for p in parts):
            raise VCBParseError(f"Invalid scale vector: {raw!r}")
        factors = []
        for p in parts:
            try:
                norm = _normalize_decimal(p, decimal_sep=decimal_sep)
                f = float(norm)
            except ValueError as exc:
                raise VCBParseError(f"Invalid scale factor {p!r}: {exc}") from exc
            if f == 0.0:
                raise VCBParseError("Scale factor cannot be zero")
            factors.append(f)
        return VCBValue(kind=VCBKind.SCALE, raw=raw, values=tuple(factors))

    # Absolute target dimension if explicit unit is given (e.g. "250mm", '10"')
    if _HAS_LENGTH_UNIT_RE.search(raw):
        try:
            mm_val, unit_explicit = parse_length_to_mm(
                raw, default_unit=default_unit, decimal_sep=decimal_sep
            )
        except ValueError as exc:
            raise VCBParseError(str(exc)) from exc
        if mm_val == 0.0:
            raise VCBParseError("Absolute scale dimension cannot be zero")
        return VCBValue(
            kind=VCBKind.SCALE_ABSOLUTE,
            raw=raw,
            value=mm_val,
            unit_explicit=unit_explicit,
        )

    try:
        norm = _normalize_decimal(raw, decimal_sep=decimal_sep)
        factor = float(norm)
    except ValueError as exc:
        raise VCBParseError(f"Invalid scale factor {raw!r}: {exc}") from exc
    if factor == 0.0:
        raise VCBParseError("Scale factor cannot be zero")
    return VCBValue(kind=VCBKind.SCALE, raw=raw, value=factor, values=(factor,))


def parse_vcb(
    text: str,
    expected_mode: Optional[str] = None,
    default_unit: str = "mm",
    decimal_sep: str = "auto",
) -> VCBValue:
    """Parse raw VCB text according to SketchPrint formal grammar (PRD Section 5.3)."""
    if expected_mode not in _VALID_MODES:
        raise ValueError(f"Unknown expected_mode: {expected_mode!r}")
    if not isinstance(text, str) or not text.strip():
        raise VCBParseError("Empty VCB input")

    raw = text.strip()

    # 1. Array multiply (*5, 5*, 5x, x5)
    mul_m = _ARRAY_MUL_PREFIX_RE.match(raw) or _ARRAY_MUL_SUFFIX_RE.match(raw)
    if mul_m:
        count = _parse_positive_int(mul_m.group(1), "Array multiplier", min_val=1)
        return VCBValue(kind=VCBKind.ARRAY_MULTIPLY, raw=raw, count=count)

    # 2. Array divide (/4, 4/) — distinct from fractions like 3/4 or 3/4"
    div_m = _ARRAY_DIV_PREFIX_RE.match(raw) or _ARRAY_DIV_SUFFIX_RE.match(raw)
    if div_m:
        count = _parse_positive_int(div_m.group(1), "Array divider", min_val=1)
        return VCBValue(kind=VCBKind.ARRAY_DIVIDE, raw=raw, count=count)

    if expected_mode == "array":
        raise VCBParseError(f"Expected array modifier (*N or /N), got {raw!r}")

    # 3. Polygon sides (6s, 12s, 48S)
    sides_m = _SIDES_RE.match(raw)
    if sides_m:
        count = _parse_positive_int(sides_m.group(1), "Polygon sides", min_val=3)
        return VCBValue(kind=VCBKind.SIDES, raw=raw, count=count)

    if expected_mode == "sides":
        raise VCBParseError(f"Expected polygon sides (<N>s), got {raw!r}")

    # 4. Arc radius modifier (e.g., 25r, 25mmr, 25 r)
    rad_m = _ARC_RADIUS_RE.match(raw)
    if rad_m and not raw.lower().endswith("rad"):
        try:
            mm_val, unit_explicit = parse_length_to_mm(
                rad_m.group(1), default_unit=default_unit, decimal_sep=decimal_sep
            )
        except ValueError as exc:
            raise VCBParseError(str(exc)) from exc
        return VCBValue(kind=VCBKind.RADIUS, raw=raw, value=mm_val, unit_explicit=unit_explicit)

    # 5. Scale mode
    if expected_mode == "scale":
        return _parse_scale(raw, decimal_sep=decimal_sep, default_unit=default_unit)

    # 6. Angle (explicit °/deg/rad or angle mode)
    if _HAS_ANGLE_UNIT_RE.search(raw) or expected_mode == "angle":
        try:
            deg_val, unit_explicit = parse_angle_to_deg(raw, decimal_sep=decimal_sep)
        except ValueError as exc:
            raise VCBParseError(str(exc)) from exc
        return VCBValue(kind=VCBKind.ANGLE, raw=raw, value=deg_val, unit_explicit=unit_explicit)

    # 7. 2D Coordinate / Dimension Pair
    if ";" in raw or _should_split_comma_as_pair(raw, expected_mode, decimal_sep):
        sep = ";" if ";" in raw else ","
        parts = raw.split(sep)
        if len(parts) != 2:
            raise VCBParseError(f"2D pair requires exactly 2 components, got {raw!r}")
        p1_str, p2_str = parts[0].strip(), parts[1].strip()
        if not p1_str and not p2_str:
            raise VCBParseError(f"Empty 2D pair: {raw!r}")

        parsed_vals = []
        any_unit_explicit = False
        for part in (p1_str, p2_str):
            if not part:
                parsed_vals.append(None)
            else:
                try:
                    mm_val, u_exp = parse_length_to_mm(
                        part, default_unit=default_unit, decimal_sep=decimal_sep
                    )
                except ValueError as exc:
                    raise VCBParseError(str(exc)) from exc
                parsed_vals.append(mm_val)
                any_unit_explicit = any_unit_explicit or u_exp
        return VCBValue(
            kind=VCBKind.PAIR_2D,
            raw=raw,
            values=(parsed_vals[0], parsed_vals[1]),
            unit_explicit=any_unit_explicit,
        )

    # 8. Scalar Length
    try:
        mm_val, unit_explicit = parse_length_to_mm(
            raw, default_unit=default_unit, decimal_sep=decimal_sep
        )
    except ValueError as exc:
        raise VCBParseError(str(exc)) from exc
    return VCBValue(kind=VCBKind.LENGTH, raw=raw, value=mm_val, unit_explicit=unit_explicit)


def parse_length(text: str, default_unit: str = "mm", decimal_sep: str = "auto") -> float:
    """Convenience helper returning scalar length in millimeters."""
    res = parse_vcb(text, expected_mode="length", default_unit=default_unit, decimal_sep=decimal_sep)
    if res.kind != VCBKind.LENGTH or res.value is None:
        raise VCBParseError(f"Expected scalar length, got {text!r}")
    return res.value


def parse_pair_2d(
    text: str, default_unit: str = "mm", decimal_sep: str = "auto"
) -> Tuple[Optional[float], Optional[float]]:
    """Convenience helper returning 2D pair (x_mm, y_mm)."""
    res = parse_vcb(text, expected_mode="pair_2d", default_unit=default_unit, decimal_sep=decimal_sep)
    if res.kind != VCBKind.PAIR_2D or res.values is None or len(res.values) != 2:
        raise VCBParseError(f"Expected 2D pair, got {text!r}")
    return res.values[0], res.values[1]


def parse_angle(text: str, decimal_sep: str = "auto") -> float:
    """Convenience helper returning angle in degrees."""
    res = parse_vcb(text, expected_mode="angle", decimal_sep=decimal_sep)
    if res.kind != VCBKind.ANGLE or res.value is None:
        raise VCBParseError(f"Expected angle, got {text!r}")
    return res.value


def parse_sides(text: str) -> int:
    """Convenience helper returning polygon side count."""
    res = parse_vcb(text, expected_mode="sides")
    if res.kind != VCBKind.SIDES or res.count is None:
        raise VCBParseError(f"Expected polygon sides, got {text!r}")
    return res.count


def parse_array(text: str) -> Tuple[VCBKind, int]:
    """Convenience helper returning (ARRAY_MULTIPLY|ARRAY_DIVIDE, count)."""
    res = parse_vcb(text, expected_mode="array")
    if res.kind not in (VCBKind.ARRAY_MULTIPLY, VCBKind.ARRAY_DIVIDE) or res.count is None:
        raise VCBParseError(f"Expected array modifier, got {text!r}")
    return res.kind, res.count


def parse_scale(text: str, default_unit: str = "mm", decimal_sep: str = "auto") -> VCBValue:
    """Convenience helper returning SCALE or SCALE_ABSOLUTE VCBValue."""
    return parse_vcb(text, expected_mode="scale", default_unit=default_unit, decimal_sep=decimal_sep)
