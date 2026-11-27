import unittest

from wojak.placeholder import draw_background


class PlaceholderTests(unittest.TestCase):
    def test_background_is_cached_but_returns_copy(self):
        a = draw_background("office", (200, 120))
        b = draw_background("office", (200, 120))
        self.assertIsNot(a, b)                              # 呼叫端拿到副本
        self.assertEqual(a.tobytes(), b.tobytes())
        a.putpixel((0, 0), (1, 2, 3))
        self.assertNotEqual(b.getpixel((0, 0)), (1, 2, 3))  # 修改副本不影響快取

    def test_background_image_file_is_loaded(self):
        import tempfile
        from pathlib import Path
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bg.png"
            Image.new("RGB", (10, 10), (10, 20, 30)).save(p)
            img = draw_background(str(p), (20, 20))
            self.assertEqual(img.size, (20, 20))
            self.assertEqual(img.getpixel((0, 0)), (10, 20, 30))


if __name__ == "__main__":
    unittest.main()
