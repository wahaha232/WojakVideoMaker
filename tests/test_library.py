import tempfile
import unittest
from pathlib import Path

from PIL import Image

from wojak.dataset import guess_emotion
from wojak.library import Library


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.src = self.base / "src"
        self.src.mkdir()
        Image.new("RGBA", (400, 500), (0, 0, 0, 0)).save(self.src / "doomer_cry.png")
        Image.new("RGB", (300, 300), (255, 0, 0)).save(self.src / "chad.jpg")
        self.lib = Library(self.base / "lib")

    def tearDown(self):
        self.lib.close()
        self.tmp.cleanup()

    def test_add_and_query(self):
        a = self.lib.add(self.src / "doomer_cry.png", "Doomer", "cry", "sad night")
        b = self.lib.add(self.src / "chad.jpg", "chad", "smug", ["yes", "chad"])
        self.assertEqual(self.lib.count(), 2)
        got = self.lib.get(a)
        self.assertEqual(got.character, "doomer")
        self.assertTrue(got.has_alpha)
        self.assertTrue(got.path(self.lib.root).exists())          # 已複製進素材庫
        self.assertTrue((self.lib.root / got.thumb).exists())      # 有縮圖
        self.assertFalse(self.lib.get(b).has_alpha)
        self.assertEqual([x.id for x in self.lib.query(character="doomer", emotion="cry")], [a])
        self.assertEqual([x.id for x in self.lib.query(keyword="night")], [a])
        self.assertEqual([x.id for x in self.lib.query(keyword="yes chad")], [b])
        self.assertEqual(self.lib.query(keyword="nothing"), [])

    def test_same_name_not_overwritten(self):
        a = self.lib.add(self.src / "chad.jpg", "chad")
        b = self.lib.add(self.src / "chad.jpg", "chad")
        self.assertNotEqual(a, b)
        self.assertEqual(self.lib.count(), 2)

    def test_update_and_remove(self):
        a = self.lib.add(self.src / "chad.jpg", "chad")
        self.lib.set_tags(a, emotion="angry", tags="boss")
        self.assertEqual(self.lib.get(a).emotion, "angry")
        path = self.lib.get(a).path(self.lib.root)
        self.lib.remove(a, delete_file=True)
        self.assertIsNone(self.lib.get(a))
        self.assertFalse(path.exists())

    def test_hidden_excluded(self):
        a = self.lib.add(self.src / "chad.jpg", "chad")
        b = self.lib.add(self.src / "chad.jpg", "chad")
        self.lib.set_hidden(a, True)
        self.assertEqual([x.id for x in self.lib.query(character="chad")], [b])
        self.assertEqual(len(self.lib.query(character="chad", include_hidden=True)), 2)
        self.assertTrue(self.lib.get(a).hidden)

    def test_guess_emotion(self):
        self.assertEqual(guess_emotion("5_Rage/angry_guy.png", "neutral"), "angry")
        self.assertEqual(guess_emotion("5_Doomer/doomer01.png", "neutral"), "neutral")


if __name__ == "__main__":
    unittest.main()
