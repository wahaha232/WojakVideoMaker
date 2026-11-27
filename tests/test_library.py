import tempfile
import unittest
from pathlib import Path

from PIL import Image

from wojak.assets import find_asset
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

    def test_character_default(self):
        a = self.lib.add(self.src / "doomer_cry.png", "doomer", "cry")
        b = self.lib.add(self.src / "chad.jpg", "doomer", "smug")
        self.lib.set_character_default("Doomer", b)
        self.assertEqual(self.lib.character_default("doomer").id, b)
        # 劇情指定 #編號 時，優先於角色預設圖
        got, exact = find_asset(self.lib, f"#{a}", "cry", "doomer")
        self.assertEqual((got.id, exact), (a, True))
        # 沒指定時用預設圖（即使表情不同）
        got, exact = find_asset(self.lib, "doomer", "cry", "doomer")
        self.assertEqual(got.id, b)
        self.assertFalse(exact)
        # 隱藏或移除預設圖後，不再使用
        self.lib.set_hidden(b, True)
        self.assertIsNone(self.lib.character_default("doomer"))
        self.lib.set_hidden(b, False)
        self.lib.remove(b)
        self.assertIsNone(self.lib.character_default("doomer"))

    def test_missing_emotion_uses_same_character(self):
        a = self.lib.add(self.src / "doomer_cry.png", "doomer", "neutral")
        got, exact = find_asset(self.lib, "doomer", "cry", "doomer")
        self.assertEqual(got.id, a)
        self.assertFalse(exact)

    def test_guess_emotion(self):
        self.assertEqual(guess_emotion("5_Rage/angry_guy.png", "neutral"), "angry")
        self.assertEqual(guess_emotion("5_Doomer/doomer01.png", "neutral"), "neutral")

    def test_add_returns_id_on_conflict(self):
        a = self.lib.add(self.src / "doomer_cry.png", "doomer", "cry")
        inside = self.lib.get(a).path(self.lib.root)
        b = self.lib.add(inside, "doomer", "smile")
        self.assertEqual(a, b)                         # 同一個檔案更新，id 不變
        self.assertEqual(self.lib.get(a).emotion, "smile")
        self.assertEqual(self.lib.count(), 1)

    def test_list_characters(self):
        a = self.lib.add(self.src / "doomer_cry.png", "Doomer", "cry")
        self.lib.add(self.src / "chad.jpg", "chad", "smug")
        self.assertEqual(self.lib.list_characters(), ["chad", "doomer"])
        self.assertEqual(self.lib.list_characters(order_by_count=True)[0], "chad")
        self.lib.set_hidden(a, True)
        self.assertEqual(self.lib.list_characters(), ["chad"])
        self.assertEqual(self.lib.list_characters(include_hidden=True), ["chad", "doomer"])

    def test_add_with_commit_false_can_be_batched(self):
        aid = self.lib.add(self.src / "chad.jpg", "chad", "smug", commit=False)
        self.assertIsNotNone(self.lib.get(aid))       # 同一個連線看得到
        self.lib.db.commit()
        with Library(self.base / "lib") as other:     # commit 後其他連線也看得到
            self.assertIsNotNone(other.get(aid))


if __name__ == "__main__":
    unittest.main()
