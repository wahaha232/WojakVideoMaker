import json
import subprocess
import sys
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest import mock

from wojak import tts


def make_silent_wav(path: Path, seconds: float = 0.5) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(tts.SAMPLE_RATE)
        w.writeframes(b"\x00\x00" * int(tts.SAMPLE_RATE * seconds))


class TTSTests(unittest.TestCase):
    def test_yunjhe_falls_back_to_yunxi(self):
        calls = []
        run_kwargs = []

        async def fake_synthesize(text, voice, mp3):
            calls.append(voice)
            if voice == tts.YUNJHE_VOICE:
                raise RuntimeError("服務暫時失敗")
            mp3.write_bytes(b"fake-mp3")
            return [{"offset": 0, "duration": 5_000_000, "text": text}]

        def fake_run(cmd, **kwargs):
            run_kwargs.append(kwargs)
            make_silent_wav(Path(cmd[-1]))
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
            if sys.platform == "win32":  # 打包版呼叫 FFmpeg 不閃黑窗
                self.assertTrue(run_kwargs)
                self.assertTrue(all(k.get("creationflags") == subprocess.CREATE_NO_WINDOW
                                    for k in run_kwargs))

    def test_concurrent_speak_same_key_keeps_files_intact(self):
        from concurrent.futures import ThreadPoolExecutor

        def fake_synthesize(text, voice, mp3):
            time.sleep(0.05)
            mp3.write_bytes(b"fake-mp3")
            return [{"offset": 0, "duration": 5_000_000, "text": text}]

        def fake_run(cmd, **kwargs):
            make_silent_wav(Path(cmd[-1]))
            return mock.Mock(returncode=0)

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(tts, "_synthesize", side_effect=fake_synthesize), \
                mock.patch.object(tts.subprocess, "run", side_effect=fake_run):
            cache = Path(d)

            def work():
                return tts.speak("同一句", "zh-CN-YunxiNeural", cache_dir=cache)

            with ThreadPoolExecutor(max_workers=2) as ex:
                got = list(ex.map(lambda _: work(), range(2)))
            self.assertAlmostEqual(got[0].duration, 0.5, places=3)
            self.assertAlmostEqual(got[1].duration, 0.5, places=3)
            leftovers = [p.name for p in cache.iterdir() if ".tmp" in p.name]
            self.assertEqual(leftovers, [])                      # 暫存檔都清掉了
            meta = json.loads(next(cache.glob("*.json")).read_text(encoding="utf-8"))
            self.assertEqual(meta["marks"][0]["text"], "同一句")
            with wave.open(str(next(cache.glob("*.wav"))), "rb") as w:
                self.assertEqual(w.getnframes(), tts.SAMPLE_RATE // 2)

    def test_corrupt_wav_cache_is_regenerated(self):
        async def fake_synthesize(text, voice, mp3):
            mp3.write_bytes(b"fake-mp3")
            return [{"offset": 0, "duration": 5_000_000, "text": text}]

        def fake_run(cmd, **kwargs):
            make_silent_wav(Path(cmd[-1]))
            return mock.Mock(returncode=0)

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(tts, "_synthesize", side_effect=fake_synthesize), \
                mock.patch.object(tts.subprocess, "run", side_effect=fake_run):
            cache = Path(d)
            first = tts.speak("句子", "zh-CN-YunxiNeural", cache_dir=cache)
            first.wav.write_bytes(b"broken")          # 模擬快取 WAV 損壞
            again = tts.speak("句子", "zh-CN-YunxiNeural", cache_dir=cache)
            self.assertAlmostEqual(again.duration, 0.5, places=3)
            self.assertGreater(again.wav.stat().st_size, 100)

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
