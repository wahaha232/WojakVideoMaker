import unittest

from wojak.publish import _main_characters
from wojak.script import load_script_text


class PublishTests(unittest.TestCase):
    def test_most_used_emotion_wins_over_non_neutral(self):
        text = """title: t
characters:
  a: {asset: wojak}
scenes:
  - type: dialog
    lines:
      - {who: a, emotion: neutral, text: 一}
      - {who: a, emotion: neutral, text: 二}
      - {who: a, emotion: neutral, text: 三}
      - {who: a, emotion: angry, text: 四}
      - {who: a, emotion: smile, text: 五}
"""
        self.assertEqual(_main_characters(load_script_text(text)), [("a", "neutral")])

    def test_non_neutral_breaks_tie(self):
        text = """title: t
characters:
  a: {asset: wojak}
scenes:
  - type: dialog
    lines:
      - {who: a, emotion: neutral, text: 一}
      - {who: a, emotion: angry, text: 二}
"""
        self.assertEqual(_main_characters(load_script_text(text)), [("a", "angry")])


if __name__ == "__main__":
    unittest.main()
