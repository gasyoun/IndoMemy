"""Check crop fractions without opening, saving, or loading image files."""
import argparse
import contextlib
import importlib.util
import io
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "crop_fragment.py"
SPEC = importlib.util.spec_from_file_location("fixture_crop_fragment", SCRIPT)
crop = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(crop)
COLOR = (214, 98, 57)


class CropFragmentBoundsTest(unittest.TestCase):
    def setUp(self):
        self.canvas = Image.new("RGB", (320, 240), COLOR)
        self.addCleanup(self.canvas.close)

    def test_fraction_over_one_is_refused_before_pillow_crop(self):
        with patch.object(Image.Image, "crop", side_effect=AssertionError(
            "Pillow crop called before rejecting an oversized fraction",
        )) as actual_crop:
            with self.assertRaisesRegex(ValueError, "frac=1.25"):
                crop.crop_square(self.canvas, "0.5,0.5,1.25", 640)
        actual_crop.assert_not_called()

    def test_cli_preflight_reports_the_card_and_exits_nonzero(self):
        rows = [
            {"id": "fixture-first", "fragment_box": "0.5,0.5,1.0"},
            {"id": "fixture-invalid", "fragment_box": "0.5,0.5,1.25"},
        ]
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as err:
                crop.check_fragment_fractions(rows, argparse.ArgumentParser(prog="crop"))
        self.assertEqual(err.exception.code, 2)
        self.assertIn("fixture-invalid: fragment_box: frac=1.25", stderr.getvalue())

    def test_fraction_one_and_existing_zero_floor_still_work(self):
        for frac, wanted in (("1.0", 240), ("0", 64)):
            with self.subTest(frac=frac):
                fragment, side, clamped, centre = crop.crop_square(
                    self.canvas, f"0.5,0.5,{frac}", 640,
                )
                with fragment:
                    self.assertEqual((side, fragment.size), (wanted, (wanted, wanted)))
                    self.assertEqual(fragment.getcolors(), [(wanted ** 2, COLOR)])
                self.assertFalse(clamped)
                self.assertEqual(centre, (0.5, 0.5))

    def test_valid_edge_clamp_stays_inside_the_master(self):
        fragment, side, clamped, centre = crop.crop_square(self.canvas, "0,1,0.5", 640)
        with fragment:
            self.assertEqual((side, fragment.size), (120, (120, 120)))
            self.assertEqual(fragment.getcolors(), [(120 ** 2, COLOR)])
        self.assertTrue(clamped)
        self.assertEqual(centre, (0.1875, 0.75))
