import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from PIL import Image

from wojak import __version__, dataset, scriptgen, updater, voices
from wojak.library import Library
from wojak.script import load_script_text


class VoicesTests(unittest.TestCase):
    def test_resolve_preset_voice(self):
        base, rate, pitch = voices.resolve_voice("preset:doomer")
        self.assertEqual(base, "zh-CN-YunjianNeural")
        self.assertEqual(rate, "-12%")
        self.assertEqual(pitch, "-8Hz")

    def test_resolve_standard_voice(self):
        self.assertEqual(voices.resolve_voice("zh-TW-HsiaoChenNeural"),
                         ("zh-TW-HsiaoChenNeural", "+0%", "+0Hz"))

    def test_voice_options_contains_presets_and_standard(self):
        keys = {k for k, _ in voices.VOICE_OPTIONS}
        self.assertIn("preset:chad", keys)
        self.assertIn("preset:soyjak", keys)
        self.assertIn("zh-CN-liaoning-XiaobeiNeural", keys)


class ScriptGenTests(unittest.TestCase):
    def test_offline_generator_all_themes_valid(self):
        for theme in scriptgen.THEMES:
            yml = scriptgen.generate_offline_yaml("測試主題", theme=theme.key, lines=8,
                                                  assets=["doomer", "chad", "wojak"], mouth=True, seed=42)
            sc = load_script_text(yml)
            self.assertEqual(sc.title, "測試主題")
            self.assertTrue(all(ch.mouth == (50.0, 65.0) for ch in sc.characters.values()))

    def test_offline_generator_no_mouth(self):
        yml = scriptgen.generate_offline_yaml("無嘴測試", theme="daily", lines=6, mouth=False, seed=1)
        sc = load_script_text(yml)
        self.assertTrue(all(ch.mouth is None for ch in sc.characters.values()))

    def test_offline_generator_unlocked_line_count(self):
        yml = scriptgen.generate_offline_yaml("長劇本", theme="workplace", lines=30, mouth=True, seed=7)
        sc = load_script_text(yml)
        total_lines = sum(len(s.lines) for s in sc.scenes)
        self.assertEqual(total_lines, 30)

    def test_llm_generator_extracts_and_validates(self):
        sample_yaml = ("```yaml\n"
                       "title: AI 測試\n"
                       "characters:\n  a: {asset: wojak, name: 小明, mouth: true}\n"
                       "scenes:\n  - {type: card, text: 開場, duration: 1}\n"
                       "```")
        fake_resp = mock.MagicMock()
        fake_resp.read.return_value = json.dumps({"choices": [{"message": {"content": sample_yaml}}]}).encode("utf-8")
        fake_resp.__enter__.return_value = fake_resp
        with mock.patch("urllib.request.urlopen", return_value=fake_resp):
            out = scriptgen.generate_llm_yaml("測試", base_url="http://localhost:11434/v1", model="qwen2.5:7b")
        sc = load_script_text(out)
        self.assertEqual(sc.title, "AI 測試")


class UpdaterTests(unittest.TestCase):
    def test_version_compare(self):
        self.assertTrue(updater.is_newer("0.4.0", "0.3.0"))
        self.assertTrue(updater.is_newer("v1.0.0", "0.9.9"))
        self.assertFalse(updater.is_newer("v0.3.0", "0.3.0"))
        self.assertFalse(updater.is_newer("0.2.9", "0.3.0"))
        self.assertGreaterEqual(updater.parse_version(__version__), (0, 3, 1))

    def test_main_window_run_has_no_local_qtimer_shadow(self):
        from wojak.gui import main_window
        self.assertNotIn("QTimer", main_window.run.__code__.co_varnames)

    def test_check_update_parses_release(self):
        payload = {
            "tag_name": "v9.9.9",
            "name": "v9.9.9",
            "body": "新功能",
            "html_url": "https://github.com/wahaha232/WojakVideoMaker/releases/tag/v9.9.9",
            "assets": [
                {"name": "WojakVideoMaker-win64-v9.9.9.zip", "size": 1234,
                 "browser_download_url": "https://example.com/a.zip", "url": "https://api.github.com/a"},
                {"name": "SHA256SUMS.txt", "size": 99,
                 "browser_download_url": "https://example.com/SHA256SUMS.txt", "url": "https://api.github.com/s"},
            ],
        }
        fake_resp = mock.MagicMock()
        fake_resp.read.return_value = json.dumps(payload).encode("utf-8")
        fake_resp.__enter__.return_value = fake_resp
        with mock.patch("urllib.request.urlopen", return_value=fake_resp), \
                mock.patch.object(updater, "_resolve_token", return_value=""):
            has_new, info = updater.check_update(current_version="0.3.0")
        self.assertTrue(has_new)
        self.assertIsNotNone(info)
        self.assertEqual(info.version, "9.9.9")
        self.assertEqual(info.asset_name, "WojakVideoMaker-win64-v9.9.9.zip")

    def test_extract_update_nested_dir(self):
        with tempfile.TemporaryDirectory() as d:
            zp = Path(d) / "pkg.zip"
            with zipfile.ZipFile(zp, "w") as zf:
                zf.writestr("WojakVideoMaker/WojakVideoMaker.exe", b"exe")
                zf.writestr("WojakVideoMaker/_internal/a.txt", b"ok")
            root = updater.extract_update(zp, Path(d) / "stage")
            self.assertTrue((root / "WojakVideoMaker.exe").exists())


class PathInferenceAndSyncTests(unittest.TestCase):
    def test_character_for_path_recognizes_imported_packs(self):
        self.assertEqual(dataset.character_for_path("wojak-faces/wj_1.png")[0], "wojak")
        self.assertEqual(dataset.character_for_path("wojak-faces/pepe_wj_3.jpg")[0], "pepe")
        self.assertEqual(dataset.character_for_path("wojak-parts/bg12.png")[0], "wojak_bg")
        ch, _emo, tags = dataset.character_for_path("wojak-parts/girl/mouth3.png")
        self.assertEqual(ch, "wojak_parts")
        self.assertIn("girl", tags)
        self.assertIn("mouth", tags)

    def test_sync_missing_indexes_untracked_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            img_dir = root / "wojak-faces"
            img_dir.mkdir(parents=True)
            Image.new("RGBA", (32, 32), (255, 0, 0, 255)).save(img_dir / "wj_test.png")
            with Library(root) as lib:
                self.assertEqual(lib.count(), 0)
                added = lib.sync_missing(dataset.character_for_path)
                self.assertEqual(added, 1)
                self.assertEqual(lib.count(), 1)
                self.assertEqual(lib.query(character="wojak")[0].tags, "wojak-faces")


if __name__ == "__main__":
    unittest.main()
