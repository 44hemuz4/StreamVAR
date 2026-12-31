"""The material is a local backdrop composite, not an opaque panel."""
import unittest
try:
    from tools.glass import glass_plate,wallpaper
    from PIL import ImageFilter
except ImportError:
    wallpaper=None

@unittest.skipUnless(wallpaper,"Pillow unavailable")
class GlassMaterialTest(unittest.TestCase):
    def test_glass_uses_blurred_background_in_both_themes(self):
        for theme in ("dark","light"):
            base=wallpaper((520,360),theme)
            scene=base.copy()
            glass_plate(scene,base.filter(ImageFilter.GaussianBlur(12)),(40,40,480,320),theme,28)
            self.assertNotEqual(scene.getpixel((90,130)),scene.getpixel((430,130)))
            self.assertNotEqual(scene.getpixel((260,180)),base.getpixel((260,180)))
            self.assertEqual(scene.getpixel((0,0)),base.getpixel((0,0)))
