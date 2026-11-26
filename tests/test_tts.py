import json
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

from wojak import tts


class TTSTests(unittest.TestCase):
    def test_yunjhe_falls_back_to_yunxi(self):
        calls = []

        async def fake_synthesize(text, voice, mp3):
            calls.append(voice)
            if voice == tts.YUNJHE_VOICE:
                raise RuntimeError("服務暫時失敗")
            mp3.write_bytes(b"fake-mp3")
            return [{"offset": 0, "duration": 5_000_000, "text": text}]

        def fake_run(cmd, **kwargs):
            wav = Path(cmd[-1])
            with wave.open(str(wav), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(tts.SAMPLE_RATE)
                w.writeframes(b"\x00\x00" * (tts.SAMPLE_RATE // 2))
            return mock.Mock(returncode=0)

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(tts, "_synthesize", side_effect=fake_synthesize), \
                mock.patch.object(tts.subprocess, "run", side_effect=fake_run), \
                mock.patch.object(tts.time, "sleep", return_value=None):
            sp = tts.speak("領薪水", tts.YUNJHE_VOICE, cache_dir=Path(d))

            self.assertEqual(sp.voice_used, tts.FALLBACK_VOICE)
            self.assertAlmostEqual(sp.duration, 0.5, places=3)
            self.assertTrue(sp.wav.exists())
            self.assertEqual(calls.count(tts.YUNJHE_VOICE), tts.RETRIES)
            self.assertIn(tts.FALLBACK_VOICE, calls)

            meta = json.loads(next(Path(d).glob("*.json")).read_text(encoding="utf-8"))
            self.assertEqual(meta["voice"], tts.FALLBACK_VOICE)

    def test_other_voice_does_not_fall_back(self):
        async def always_fail(text, voice, mp3):
            raise RuntimeError("服務失敗")

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(tts, "_synthesize", side_effect=always_fail), \
                mock.patch.object(tts.time, "sleep", return_value=None):
            with self.assertRaises(RuntimeError):
                tts.speak("你好", "zh-TW-HsiaoChenNeural", cache_dir=Path(d))


if __name__ == "__main__":
    unittest.main()
