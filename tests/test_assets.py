import gc
import tempfile
import unittest
import weakref
from pathlib import Path

from PIL import Image

from wojak.assets import AssetResolver


class AssetResolverTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.img = self.base / "a.png"
        Image.new("RGBA", (60, 80), (255, 0, 0, 255)).save(self.img)

    def tearDown(self):
        self.tmp.cleanup()

    def test_cache_is_per_instance_and_released(self):
        r = AssetResolver(root=self.base / "lib", use_library=False)
        first = r.character_image(str(self.img), "neutral", "a")
        second = r.character_image(str(self.img), "neutral", "a")
        self.assertIs(first, second)                       # 同一個 resolver 內有快取
        ref = weakref.ref(r)
        del r, first, second
        gc.collect()
        self.assertIsNone(ref())                           # 沒有被類別層級快取留住

    def test_file_not_locked_after_load(self):
        r = AssetResolver(root=self.base / "lib", use_library=False)
        out = r.character_image(str(self.img), "neutral")
        self.assertEqual(out.size, (600, 700))
        self.img.unlink()                                  # Windows：檔案沒關會被鎖住
        self.assertFalse(self.img.exists())
        r.close()

    def test_different_resolvers_have_separate_cache(self):
        a = AssetResolver(root=self.base / "lib", use_library=False)
        b = AssetResolver(root=self.base / "lib", use_library=False)
        img_a = a.character_image(str(self.img), "neutral")
        img_b = b.character_image(str(self.img), "neutral")
        self.assertIsNot(img_a, img_b)


if __name__ == "__main__":
    unittest.main()
