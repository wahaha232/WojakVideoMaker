import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from wojak.cutout import cutout, has_transparency, remove_white_background


class CutoutTests(unittest.TestCase):
    def test_white_background_becomes_transparent(self):
        img = Image.new("RGB", (200, 200), (255, 255, 255))
        ImageDraw.Draw(img).ellipse((40, 40, 160, 160), fill=(20, 20, 20))
        out = remove_white_background(img)
        self.assertEqual(out.getpixel((0, 0))[3], 0)          # 邊緣白色 → 透明
        self.assertEqual(out.getpixel((100, 100))[3], 255)    # 角色內部 → 保留

    def test_magenta_inside_character_is_kept(self):
        """原圖角色內部有純洋紅時，不能被當成背景挖掉（舊版用洋紅當標記色會誤刪）。"""
        img = Image.new("RGB", (200, 200), (255, 255, 255))
        d = ImageDraw.Draw(img)
        d.rectangle((40, 40, 160, 160), fill=(20, 20, 20))
        d.rectangle((90, 90, 110, 110), fill=(255, 0, 255))
        out = remove_white_background(img)
        r, g, b, a = out.getpixel((100, 100))
        self.assertEqual((r, g, b), (255, 0, 255))
        self.assertEqual(a, 255)

    def test_has_transparency(self):
        self.assertTrue(has_transparency(Image.new("RGBA", (10, 10), (0, 0, 0, 0))))
        self.assertFalse(has_transparency(Image.new("RGB", (10, 10), (255, 255, 255))))

    def test_cutout_white_writes_png(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            src = base / "in.jpg"
            Image.new("RGB", (120, 120), (255, 255, 255)).save(src)
            dest = base / "out"
            used = cutout(src, dest, "white")
            self.assertEqual(used, "white")
            self.assertTrue((base / "out.png").exists())


if __name__ == "__main__":
    unittest.main()
