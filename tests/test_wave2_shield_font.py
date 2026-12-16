"""Offline font checks for the shield; no real meme records are used."""

import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageFont


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "gen_wave2_shield.py"
SPEC = importlib.util.spec_from_file_location("shield_fixture", SCRIPT)
shield = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(shield)


class ShieldFontTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="shield-fixture-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def installed_font_path(self, name):
        try:
            font = ImageFont.truetype(name, 20)
        except OSError:
            self.skipTest(f"The local test font {name} is not installed")
        if not isinstance(font.path, str) or not Path(font.path).is_file():
            self.skipTest("The local test font does not expose a file path")
        return Path(font.path)

    def test_missing_or_unreadable_font_explains_the_font_option(self):
        absent = self.root / "absent.ttf"
        # The basename of a real installed font must not rescue invalid bytes.
        bad = self.root / "DejaVuSans.ttf"
        bad.write_bytes(b"synthetic non-font")
        for path, message in ((absent, "не найден"), (bad, "Не удалось открыть")):
            with self.subTest(path=path):
                with self.assertRaises(ValueError) as ctx:
                    shield.load_shield_fonts(path, "Кириллица")
                self.assertIn(message, str(ctx.exception))
                self.assertIn("--font PATH", str(ctx.exception))

    def test_dejavu_is_not_a_fallback_for_devanagari(self):
        with self.assertRaisesRegex(ValueError, r"U\+0926.*--font PATH"):
            shield.load_shield_fonts(self.installed_font_path("DejaVuSans.ttf"),
                                     "Кириллица देवनागरी धर्म")

    def test_devanagari_line_with_an_installed_supporting_font(self):
        sample = "देवनागरी धर्म"
        fonts = shield.load_shield_fonts(
            self.installed_font_path("NotoSansDevanagari-Regular.ttf"), sample,
        )
        self.assertTrue(any(bytes(fonts[0].getmask(sample, mode="L"))))

    def test_explicit_font_renders_eight_synthetic_cyrillic_cards(self):
        ids = [f"FIXTURE-{i:02}" for i in range(1, 9)]
        images = {}
        for i, card in enumerate(ids, 1):
            fixture = io.BytesIO()
            Image.new("RGB", (32, 48), (i * 20, 120, 80)).save(fixture, format="PNG")
            fixture.seek(0)
            images[card] = fixture
        output = self.root / "synthetic-shield.png"
        with patch.multiple(shield, ORDER=ids, CAPTIONS=dict.fromkeys(ids, "Пробная карточка"),
                            SHIELD=output, SHIELD_TITLE="Нейтральный щит"):
            fonts = shield.load_shield_fonts(self.installed_font_path("DejaVuSans.ttf"))
            shield.build_shield(images, fonts)
        with Image.open(output) as actual:
            self.assertEqual(actual.size, (1680, 1034))
            self.assertEqual(actual.format, "PNG")


if __name__ == "__main__":
    unittest.main()
