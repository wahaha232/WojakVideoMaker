import tempfile
import unittest
from pathlib import Path
from unittest import mock

from wojak import assets
from wojak.assets import AssetResolver
from wojak.compose import font, render_card, render_dialog_line
from wojak.script import load_script_text

SCRIPT = """title: 測試
characters:
  a: {asset: wojak, name: 小明}
  b: {asset: npc, name: 小華}
scenes:
  - {type: card, text: 早安, duration: 1.5}
  - type: dialog
    background: office
    lines:
      - {who: a, emotion: smile, text: 你好}
      - {who: b, emotion: sad, text: 再見}
"""


class ComposeTests(unittest.TestCase):
    def test_render_card_size_and_mode(self):
        script = load_script_text(SCRIPT)
        img = render_card(script.scenes[0])
        self.assertEqual(img.size, (1920, 1080))
        self.assertEqual(img.mode, "RGB")

    def test_render_dialog_line_uses_resolver(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(assets, "CACHE_DIR", Path(d) / "cache"):
            script = load_script_text(SCRIPT)
            resolver = AssetResolver(root=Path(d) / "lib", use_library=False)
            img = render_dialog_line(script, script.scenes[1], 0, resolver=resolver)
            self.assertEqual(img.size, (1920, 1080))
            self.assertEqual(img.mode, "RGB")
            self.assertIn(("wojak", "smile"), resolver.report)
            self.assertIn(("npc", "neutral"), resolver.report)

    def test_mouth_overlay_only_when_requested(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(assets, "CACHE_DIR", Path(d) / "cache"):
            script = load_script_text(SCRIPT.replace("name: 小明}", "name: 小明, mouth: [50, 55]}"))
            scene = script.scenes[1]
            resolver = AssetResolver(root=Path(d) / "lib", use_library=False)
            closed = render_dialog_line(script, scene, 0, resolver=resolver, mouth=0.0)
            opened = render_dialog_line(script, scene, 0, resolver=resolver, mouth=1.0)
            self.assertNotEqual(closed.tobytes(), opened.tobytes())
            self.assertEqual(closed.size, (1920, 1080))
            plain = render_dialog_line(script, scene, 0, resolver=resolver)
            self.assertNotEqual(plain.tobytes(), opened.tobytes())

    def test_font_error_lists_candidates(self):
        font.cache_clear()
        with mock.patch("wojak.compose.FONT_CANDIDATES", ["C:/no/such/font.ttf"]):
            with self.assertRaises(FileNotFoundError) as cm:
                font(20)
            self.assertIn("C:/no/such/font.ttf", str(cm.exception))
        font.cache_clear()   # 不讓失敗的候選清單留在快取狀態（例外不會被快取，但保持乾淨）


if __name__ == "__main__":
    unittest.main()
