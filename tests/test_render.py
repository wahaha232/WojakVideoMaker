import tempfile
import threading
import time
import unittest
import uuid
import wave
from pathlib import Path
from unittest import mock

from PIL import Image

from wojak import compose, tts
from wojak.render import RenderCancelled, concat_path, render_video, srt_time
from wojak.script import load_script_text

SCRIPT_TWO = """title: 測試影片
characters:
  a: {asset: wojak, name: 小明}
scenes:
  - {type: card, text: 開場, duration: 0.5}
  - type: dialog
    lines:
      - {who: a, emotion: neutral, text: 第一句。第二句。}
"""


class FakePopen:
    """假的 FFmpeg：建立輸出檔後立刻成功結束（也當 imageio_ffmpeg 驗證用）。"""

    def __init__(self, cmd, **kwargs):
        self.returncode = 0
        if str(cmd[-1]).lower().endswith(".mp4"):
            Path(cmd[-1]).write_bytes(b"fake-mp4")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def communicate(self, timeout=None):
        return "", ""

    def terminate(self):
        pass

    def kill(self):
        pass

    def wait(self, timeout=None):
        return 0


def make_wav(path: Path, seconds: float = 0.5) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(tts.SAMPLE_RATE)
        w.writeframes(b"\x00\x00" * int(tts.SAMPLE_RATE * seconds))


def fake_speech(folder: Path, text: str, voice: str) -> tts.Speech:
    wav = folder / f"{uuid.uuid4().hex}.wav"
    make_wav(wav)
    return tts.Speech(wav, 0.5, [(0.0, 0.25, "第一句。"), (0.25, 0.5, "第二句。")], voice)


class RenderVideoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.patches = [
            mock.patch.object(compose, "render_card", lambda scene: Image.new("RGB", (64, 36))),
            mock.patch.object(compose, "render_dialog_line", lambda *a, **k: Image.new("RGB", (64, 36))),
            mock.patch.object(tts, "speak", side_effect=lambda text, voice: fake_speech(self.base, text, voice)),
            mock.patch("wojak.publish.write_upload_info", lambda *a, **k: ("缩图", "上傳")),
            mock.patch("wojak.render.subprocess.Popen", FakePopen),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_no_burn_saves_one_frame_per_line_but_keeps_srt_cues(self):
        script = load_script_text(SCRIPT_TWO)
        out = self.base / "out"
        mp4 = render_video(script, out, log=lambda *_: None, burn_subtitles=False)
        frames = sorted((out / "frames").glob("*.png"))
        self.assertEqual([p.name for p in frames], ["scene01.png", "scene02_line01.png"])
        srt = (out / "subtitles.srt").read_text(encoding="utf-8")
        self.assertEqual(srt.count("-->"), 2)          # 字幕仍逐句
        self.assertTrue(mp4.exists())
        self.assertFalse(list(out.glob(".*.tmp.mp4")))

    def test_burn_saves_one_frame_per_sentence_and_lead_in(self):
        script = load_script_text(SCRIPT_TWO)
        out = self.base / "out"
        render_video(script, out, log=lambda *_: None, burn_subtitles=True)
        names = sorted(p.name for p in (out / "frames").glob("*.png"))
        self.assertEqual(names, ["scene01.png", "scene02_line01_01.png", "scene02_line01_02.png",
                                 "scene02_line01_lead.png"])
        # 第一句字幕要等 LEAD_IN 結束才出現（卡 0.5 秒 + lead-in 0.15 秒）
        srt = (out / "subtitles.srt").read_text(encoding="utf-8")
        self.assertIn("00:00:00,650 -->", srt)

    def test_thumbnail_failure_does_not_fail_video(self):
        script = load_script_text(SCRIPT_TWO)
        out = self.base / "out"
        logs = []
        with mock.patch("wojak.publish.write_upload_info", side_effect=RuntimeError("縮圖壞了")):
            mp4 = render_video(script, out, log=logs.append, burn_subtitles=False)
        self.assertTrue(mp4.exists())
        self.assertTrue(any("縮圖" in ln for ln in logs))

    def test_cancel_before_start_raises_and_leaves_no_mp4(self):
        script = load_script_text(SCRIPT_TWO)
        out = self.base / "out"
        event = threading.Event()
        event.set()
        with self.assertRaises(RenderCancelled):
            render_video(script, out, log=lambda *_: None, cancel_event=event)
        self.assertFalse(list(out.glob("*.mp4")))

    def test_tts_is_limited_parallel(self):
        lines = "\n".join(f"      - {{who: a, emotion: neutral, text: 第{i}句。}}" for i in range(6))
        script = load_script_text("title: 並行\ncharacters:\n  a: {asset: wojak}\nscenes:\n"
                                  "  - type: dialog\n    lines:\n" + lines + "\n")
        state = {"active": 0, "max": 0}
        lock = threading.Lock()

        def slow_speak(text, voice):
            with lock:
                state["active"] += 1
                state["max"] = max(state["max"], state["active"])
            time.sleep(0.15)
            with lock:
                state["active"] -= 1
            return fake_speech(self.base, text, voice)

        with mock.patch.object(tts, "speak", side_effect=slow_speak):
            render_video(script, self.base / "out2", log=lambda *_: None)
        self.assertGreaterEqual(state["max"], 2)       # 真的有並行（上限 3）
        self.assertLessEqual(state["max"], 3)

    def test_rerender_clears_old_frames(self):
        script = load_script_text(SCRIPT_TWO)
        out = self.base / "out_rerender"
        render_video(script, out, log=lambda *_: None, burn_subtitles=True)
        self.assertTrue((out / "frames" / "scene02_line01_01.png").exists())
        render_video(script, out, log=lambda *_: None, burn_subtitles=False)
        names = sorted(p.name for p in (out / "frames").glob("*.png"))
        self.assertEqual(names, ["scene01.png", "scene02_line01.png"])

    def test_cancel_during_tts_prefetch(self):
        lines = "\n".join(f"      - {{who: a, emotion: neutral, text: 第{i}句。}}" for i in range(6))
        script = load_script_text("title: 取消\ncharacters:\n  a: {asset: wojak}\nscenes:\n"
                                  "  - type: dialog\n    lines:\n" + lines + "\n")
        event = threading.Event()

        def slow_speak(text, voice):
            time.sleep(0.2)
            return fake_speech(self.base, text, voice)

        with mock.patch.object(tts, "speak", side_effect=slow_speak):
            timer = threading.Timer(0.1, event.set)
            timer.start()
            try:
                with self.assertRaises(RenderCancelled):
                    render_video(script, self.base / "out_cancel", log=lambda *_: None, cancel_event=event)
            finally:
                timer.cancel()
        time.sleep(0.3)                                 # 讓背景 TTS 執行緒收尾
        self.assertFalse(list((self.base / "out_cancel").glob("*.mp4")))



class RenderTests(unittest.TestCase):
    def test_srt_time(self):
        self.assertEqual(srt_time(0), "00:00:00,000")
        self.assertEqual(srt_time(3725.5), "01:02:05,500")

    def test_concat_path_escapes_single_quote(self):
        got = concat_path(Path("C:/tmp/it's/frame.png"))
        self.assertEqual(got, "C:/tmp/it'\\''s/frame.png")


if __name__ == "__main__":
    unittest.main()
