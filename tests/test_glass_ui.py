"""Regression checks for the fixed-size style assets."""
import unittest
from pathlib import Path
from tools.glass import MAX_ASSET_EDGE, png_image

class GlassMaterialTest(unittest.TestCase):
    def test_monochrome_palette_except_primary_action(self):
        from tools.midnight import PALETTES
        for theme,palette in PALETTES.items():
            for role,color in palette.items():
                if role in {"ACC","ACC_HOVER","ACC_DOWN"}:
                    continue
                self.assertEqual(len({color[1:3],color[3:5],color[5:7]}),1,(theme,role,color))

    def test_only_bounded_assets_without_dynamic_render_callbacks(self):
        self.assertLessEqual(MAX_ASSET_EDGE,96)
        with self.assertRaises(ValueError):
            png_image(None,3840,2160,None)
        source=Path(__file__).parents[1].joinpath("tools/glass.py").read_text()
        for forbidden in ("ImageFilter","PhotoImage.configure","bind(","after_idle","after("):
            self.assertNotIn(forbidden,source)
