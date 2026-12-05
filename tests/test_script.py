import unittest
from pathlib import Path

from wojak.compose import font, wrap_text
from wojak.script import ScriptError, load_script, load_script_text

ROOT = Path(__file__).resolve().parent.parent


class ScriptTests(unittest.TestCase):
    def test_example_loads(self):
        s = load_script(ROOT / "examples" / "第一天上班.yaml")
        self.assertEqual(s.title, "第一天上班")
        self.assertEqual(len(s.scenes), 4)
        self.assertEqual(s.characters["boss"].asset, "chad")
        self.assertEqual(s.scenes[1].lines[0].emotion, "smile")

    def test_reports_all_errors(self):
        text = """
title: 測試
characters:
  a: { voice: x }
scenes:
  - type: movie
  - type: dialog
    lines:
      - { who: b, emotion: dancing, text: 你好 }
      - { who: a }
  - type: card
    duration: 99
"""
        with self.assertRaises(ScriptError) as cm:
            load_script_text(text)
        msg = "\n".join(cm.exception.errors)
        self.assertIn("缺少 asset", msg)
        self.assertIn("type 必須是", msg)
        self.assertIn("「b」不在 characters", msg)
        self.assertIn("表情「dancing」不支援", msg)
        self.assertIn("缺少 text（台詞）", msg)
        self.assertIn("card）缺少 text", msg)

    def test_emotion_alias(self):
        s = load_script_text("title: t\ncharacters: {a: {asset: x}}\n"
                             "scenes:\n  - {type: dialog, lines: [{who: a, emotion: Happy, text: 嗨}]}\n")
        self.assertEqual(s.scenes[0].lines[0].emotion, "smile")

    def test_voice_note_stripped(self):
        s = load_script_text("title: t\ncharacters: {a: {asset: x, voice: zh-TW-HsiaoYuNeural（女）}}\n"
                             "scenes:\n  - {type: card, text: 嗨}\n")
        self.assertEqual(s.characters["a"].voice, "zh-TW-HsiaoYuNeural")

    def test_prompt_extract(self):
        from wojak.prompt import build_prompt, extract_yaml
        self.assertIn("健身房", build_prompt("健身房"))
        self.assertEqual(extract_yaml("好的\n```yaml\ntitle: x\n```\n"), "title: x\n")

    def test_yaml_syntax_error_has_position(self):
        with self.assertRaises(ScriptError) as cm:
            load_script_text("title: x\nscenes: [\n")
        self.assertIn("YAML 語法錯誤", cm.exception.errors[0])

    def test_wrap_keeps_punctuation(self):
        f = font(58)
        lines = wrap_text("我已經不記得週末長什麼樣子了。", f, int(f.getlength("我已經不記得週末長什麼樣子了")))
        self.assertEqual(lines, ["我已經不記得週末長什麼樣子了。"])

    def test_card_duration_rejects_nan_and_inf(self):
        text = ("title: t\ncharacters: {a: {asset: x}}\nscenes:\n"
                "  - {type: card, text: 一, duration: .nan}\n"
                "  - {type: card, text: 二, duration: .inf}\n")
        with self.assertRaises(ScriptError) as cm:
            load_script_text(text)
        msg = "\n".join(cm.exception.errors)
        self.assertEqual(msg.count("duration 必須是 0.5～30 的秒數"), 2)

    def test_mouth_setting(self):
        s = load_script_text("title: t\ncharacters:\n"
                             "  a: {asset: x, mouth: true}\n"
                             "  b: {asset: y, mouth: [40, 70]}\n"
                             "  c: {asset: z}\n"
                             "scenes:\n  - {type: card, text: 嗨}\n")
        self.assertEqual(s.characters["a"].mouth, (50.0, 65.0))
        self.assertEqual(s.characters["b"].mouth, (40.0, 70.0))
        self.assertIsNone(s.characters["c"].mouth)

    def test_mouth_invalid_values(self):
        text = ("title: t\ncharacters:\n"
                "  a: {asset: x, mouth: [200, 10]}\n"
                "  b: {asset: y, mouth: 嘴巴}\n"
                "scenes:\n  - {type: card, text: 嗨}\n")
        with self.assertRaises(ScriptError) as cm:
            load_script_text(text)
        self.assertEqual("\n".join(cm.exception.errors).count("mouth 必須是"), 2)

    def test_numeric_text_fields_are_coerced(self):
        s = load_script_text("title: 2026\ncharacters: {1: {asset: 5}}\n"
                             "scenes:\n  - {type: card, text: 123, duration: 1}\n")
        self.assertEqual(s.title, "2026")
        self.assertEqual(s.characters["1"].asset, "5")
        self.assertEqual(s.scenes[0].text, "123")


if __name__ == "__main__":
    unittest.main()
