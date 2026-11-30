"""Headless unit tests for VCB formal grammar and unit conversions (PRD Section 5.3)."""

from __future__ import annotations

import math
import unittest

from sketchprint.core.units_helper import format_angle, format_length, parse_length_to_mm
from sketchprint.core.vcb_parser import (
    VCBKind,
    VCBParseError,
    parse_angle,
    parse_array,
    parse_length,
    parse_pair_2d,
    parse_scale,
    parse_sides,
    parse_vcb,
)


class TestVCBParser(unittest.TestCase):
    def test_scalar_lengths_metric_and_default(self) -> None:
        self.assertAlmostEqual(parse_length("25"), 25.0, places=6)
        self.assertAlmostEqual(parse_length("-12.5"), -12.5, places=6)
        self.assertAlmostEqual(parse_length("2.5m"), 2500.0, places=6)
        self.assertAlmostEqual(parse_length("15cm"), 150.0, places=6)
        self.assertAlmostEqual(parse_length("12mm"), 12.0, places=6)
        self.assertAlmostEqual(parse_length("0.01km"), 10000.0, places=4)
        self.assertAlmostEqual(parse_length("500um"), 0.5, places=6)
        self.assertAlmostEqual(parse_length("10", default_unit="cm"), 100.0, places=6)

        val, explicit = parse_length_to_mm("25")
        self.assertAlmostEqual(val, 25.0)
        self.assertFalse(explicit)
        val2, explicit2 = parse_length_to_mm("25mm")
        self.assertAlmostEqual(val2, 25.0)
        self.assertTrue(explicit2)

    def test_imperial_and_compound_fractions(self) -> None:
        self.assertAlmostEqual(parse_length('3/4"'), 19.05, places=4)
        self.assertAlmostEqual(parse_length('1 1/2"'), 38.1, places=4)
        self.assertAlmostEqual(parse_length("1' 6\""), 457.2, places=4)
        self.assertAlmostEqual(parse_length("2'3\""), 685.8, places=4)
        self.assertAlmostEqual(parse_length("-2' 3 1/2\""), -(2 * 304.8 + 3.5 * 25.4), places=4)
        self.assertAlmostEqual(parse_length("2in"), 50.8, places=4)
        self.assertAlmostEqual(parse_length("1ft"), 304.8, places=4)
        self.assertAlmostEqual(parse_length("1yd"), 914.4, places=4)

    def test_locale_decimal_and_2d_pairs(self) -> None:
        # Comma decimal in auto / pt_BR
        self.assertAlmostEqual(parse_length("12,5", decimal_sep="auto"), 12.5, places=6)
        self.assertAlmostEqual(parse_length("12,5", decimal_sep=","), 12.5, places=6)

        # Semicolon pairs (always unambiguous)
        self.assertEqual(parse_pair_2d("100;50"), (100.0, 50.0))
        self.assertEqual(parse_pair_2d("100,5;50,2", decimal_sep=","), (100.5, 50.2))
        self.assertEqual(parse_pair_2d("2m;80cm"), (2000.0, 800.0))

        # Comma pairs
        self.assertEqual(parse_pair_2d("100,50", decimal_sep="."), (100.0, 50.0))
        self.assertEqual(parse_pair_2d("100, 50"), (100.0, 50.0))
        self.assertEqual(parse_pair_2d(",50"), (None, 50.0))
        self.assertEqual(parse_pair_2d("50,"), (50.0, None))
        self.assertEqual(parse_pair_2d(";45"), (None, 45.0))

        # parse_vcb auto-detection of pair
        res = parse_vcb("100, 50")
        self.assertEqual(res.kind, VCBKind.PAIR_2D)
        self.assertEqual(res.values, (100.0, 50.0))

    def test_array_modifiers(self) -> None:
        self.assertEqual(parse_array("*5"), (VCBKind.ARRAY_MULTIPLY, 5))
        self.assertEqual(parse_array("5*"), (VCBKind.ARRAY_MULTIPLY, 5))
        self.assertEqual(parse_array("5x"), (VCBKind.ARRAY_MULTIPLY, 5))
        self.assertEqual(parse_array("x5"), (VCBKind.ARRAY_MULTIPLY, 5))
        self.assertEqual(parse_array("/4"), (VCBKind.ARRAY_DIVIDE, 4))
        self.assertEqual(parse_array("/ 6"), (VCBKind.ARRAY_DIVIDE, 6))

        for bad in ("*0", "*-2", "*2.5", "/0", "/-1"):
            with self.assertRaises(VCBParseError):
                parse_vcb(bad)

    def test_polygon_sides(self) -> None:
        self.assertEqual(parse_sides("6s"), 6)
        self.assertEqual(parse_sides("12s"), 12)
        self.assertEqual(parse_sides("48S"), 48)
        for bad in ("2s", "0s", "3.5s", "-4s"):
            with self.assertRaises(VCBParseError):
                parse_vcb(bad)

    def test_angles(self) -> None:
        self.assertAlmostEqual(parse_angle("45"), 45.0, places=6)
        self.assertAlmostEqual(parse_angle("45°"), 45.0, places=6)
        self.assertAlmostEqual(parse_angle("-30deg"), -30.0, places=6)
        self.assertAlmostEqual(parse_angle(f"{math.pi / 2:.7f}rad"), 90.0, places=3)

    def test_scale_and_mirror(self) -> None:
        s1 = parse_scale("-1")
        self.assertEqual(s1.kind, VCBKind.SCALE)
        self.assertAlmostEqual(s1.value, -1.0)

        s2 = parse_scale("0.5")
        self.assertEqual(s2.kind, VCBKind.SCALE)
        self.assertAlmostEqual(s2.value, 0.5)

        s3 = parse_scale("1.5;1;2")
        self.assertEqual(s3.kind, VCBKind.SCALE)
        self.assertEqual(s3.values, (1.5, 1.0, 2.0))

        s4 = parse_scale("1.5,1,2", decimal_sep=".")
        self.assertEqual(s4.kind, VCBKind.SCALE)
        self.assertEqual(s4.values, (1.5, 1.0, 2.0))

        s_abs = parse_scale("250mm")
        self.assertEqual(s_abs.kind, VCBKind.SCALE_ABSOLUTE)
        self.assertAlmostEqual(s_abs.value, 250.0)
        self.assertTrue(s_abs.unit_explicit)

        s_abs_m = parse_scale("1.2m")
        self.assertEqual(s_abs_m.kind, VCBKind.SCALE_ABSOLUTE)
        self.assertAlmostEqual(s_abs_m.value, 1200.0)

        for bad in ("0", "0mm", "1;0;2"):
            with self.assertRaises(VCBParseError):
                parse_scale(bad)

    def test_arc_radius(self) -> None:
        res = parse_vcb("25r", expected_mode="arc")
        self.assertEqual(res.kind, VCBKind.RADIUS)
        self.assertAlmostEqual(res.value, 25.0)

        res2 = parse_vcb("2.5cmr", expected_mode="arc")
        self.assertEqual(res2.kind, VCBKind.RADIUS)
        self.assertAlmostEqual(res2.value, 25.0)

    def test_invalid_inputs_rejected(self) -> None:
        invalid = ["", "   ", "abc", "10xyz", "10..5", '1/0"', "nan", "inf", ";", ","]
        for expr in invalid:
            with self.assertRaises(VCBParseError, msg=f"Should reject {expr!r}"):
                parse_vcb(expr)

    def test_formatting_helpers(self) -> None:
        self.assertEqual(format_length(250.0, unit="mm", precision=1), "250.0 mm")
        self.assertEqual(format_length(2500.0, unit="m", precision=2, decimal_sep=","), "2,50 m")
        self.assertEqual(format_angle(45.0, precision=1), "45.0°")


if __name__ == "__main__":
    unittest.main()
