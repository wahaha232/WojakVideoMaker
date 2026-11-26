"""完整算圖：劇情 → 畫面＋配音＋字幕 → MP4（1920x1080、30fps、H.264＋AAC）。

時間軸規則：
- card：沒有配音，顯示 duration 秒
- dialog：每句台詞顯示「配音長度＋LINE_GAP」秒；配音若有多個句子，字幕逐句切換
字幕直接畫進畫面（底部字幕列），另外輸出 .srt 方便上傳 YouTube。
"""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw

from . import compose, tts
from .script import Script

FPS = 30
LINE_GAP = 0.4      # 每句台詞後的停頓（秒）
LEAD_IN = 0.15      # 每句台詞開口前的停頓（秒）


@dataclass
class Segment:
    image: Path
    start: float
    end: float


def draw_subtitle(img: Image.Image, text: str) -> Image.Image:
    img = img.convert("RGBA")
    w, h = img.size
    fnt = compose.font(48)
    lines = compose.wrap_text(text, fnt, int(w * 0.85))
    asc, desc = fnt.getmetrics()
    lh = asc + desc + 8
    box_h = lh * len(lines) + 28
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    box_w = max(fnt.getlength(ln) for ln in lines) + 60
    top = h - box_h - 40
    od.rounded_rectangle(((w - box_w) / 2, top, (w + box_w) / 2, top + box_h), radius=14, fill=(0, 0, 0, 150))
    img = Image.alpha_composite(img, overlay)
    d = ImageDraw.Draw(img)
    for i, ln in enumerate(lines):
        d.text(((w - fnt.getlength(ln)) / 2, top + 14 + i * lh), ln, font=fnt, fill=(255, 255, 255),
               stroke_width=2, stroke_fill=(0, 0, 0))
    return img.convert("RGB")


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def render_video(script: Script, out_dir: str | Path, log: Callable[[str], None] = print,
                 progress: Callable[[int, int], None] | None = None, resolver=None,
                 burn_subtitles: bool = False) -> Path:
    """progress(完成步數, 總步數)：每個字卡、每句台詞各一步，最後 FFmpeg 一步。
    resolver：素材查找器（背景執行緒要傳自己建立的，SQLite 連線不能跨執行緒）。
    burn_subtitles：是否把台詞燒成底部字幕；關閉時對話框仍顯示台詞，SRT 照常輸出。
    字卡本來就會顯示文字，不會另外加底部字幕。"""
    out = Path(out_dir)
    total_steps = sum(1 if s.type == "card" else len(s.lines) for s in script.scenes) + 1
    step = 0

    def tick():
        nonlocal step
        step += 1
        if progress:
            progress(step, total_steps)

    frames_dir = out / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    segments: list[Segment] = []
    audio: list[tuple[str, object]] = []
    cues: list[tuple[float, float, str]] = []
    t = 0.0

    for i, scene in enumerate(script.scenes, 1):
        if scene.type == "card":
            p = frames_dir / f"scene{i:02d}.png"
            compose.render_card(scene).save(p)
            segments.append(Segment(p, t, t + scene.duration))
            audio.append(("silence", scene.duration))
            t += scene.duration
            log(f"場景 {i}（字卡）{scene.duration:.1f} 秒")
            tick()
            continue
        for j, line in enumerate(scene.lines, 1):
            ch = script.characters[line.who]
            sp = tts.speak(line.text, ch.voice)
            if sp.voice_used and sp.voice_used != ch.voice:
                log(f"場景 {i} 第 {j} 句（{ch.name}）改用備援聲音 {sp.voice_used}（原 {ch.voice} 失敗）")
            base = compose.render_dialog_line(script, scene, j - 1, resolver=resolver)
            line_len = LEAD_IN + sp.duration + LINE_GAP
            # 字幕逐句：每句從自己的開始到下一句開始（最後一句到這行結束）
            sents = sp.sentences
            for k, (s_start, _s_end, s_text) in enumerate(sents):
                seg_start = t if k == 0 else t + LEAD_IN + s_start
                seg_end = t + LEAD_IN + sents[k + 1][0] if k + 1 < len(sents) else t + line_len
                p = frames_dir / f"scene{i:02d}_line{j:02d}_{k + 1:02d}.png"
                (draw_subtitle(base, s_text) if burn_subtitles else base).save(p)
                segments.append(Segment(p, seg_start, seg_end))
                cues.append((t + LEAD_IN + s_start, min(seg_end, t + LEAD_IN + _s_end + 0.3), s_text))
            audio += [("silence", LEAD_IN), ("wav", sp.wav), ("silence", LINE_GAP)]
            log(f"場景 {i} 第 {j} 句（{ch.name}）配音 {sp.duration:.2f} 秒，字幕 {len(sents)} 段")
            t += line_len
            tick()

    # 音訊
    wav_path = out / "audio.wav"
    audio_len = tts.write_wav(wav_path, audio)

    # 字幕檔
    srt = out / "subtitles.srt"
    srt.write_text("".join(f"{n}\n{srt_time(a)} --> {srt_time(b)}\n{txt}\n\n" for n, (a, b, txt) in enumerate(cues, 1)),
                   encoding="utf-8")

    # 影像：concat 清單（時間點對齊到影格，避免累積誤差）
    lst = out / "frames.txt"
    rows = []
    for seg in segments:
        f0, f1 = round(seg.start * FPS), round(seg.end * FPS)
        rows.append(f"file '{seg.image.resolve().as_posix()}'\nduration {(f1 - f0) / FPS:.6f}\n")
    rows.append(f"file '{segments[-1].image.resolve().as_posix()}'\n")  # concat 格式要求最後一張再列一次
    lst.write_text("".join(rows), encoding="utf-8")

    title = re.sub(r'[\\/:*?"<>|\s]+', "_", script.title).strip("_") or out.name
    mp4 = out / f"{title}.mp4"
    cmd = [tts.ffmpeg_exe(), "-y", "-loglevel", "error",
           "-f", "concat", "-safe", "0", "-i", str(lst),
           "-i", str(wav_path),
           "-vf", f"fps={FPS},format=yuv420p",
           "-c:v", "libx264", "-preset", "medium", "-tune", "stillimage", "-crf", "20",
           "-c:a", "aac", "-b:a", "160k",
           "-t", f"{t:.3f}", "-movflags", "+faststart", str(mp4)]
    log("FFmpeg 合成中……")
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg 失敗：{r.stderr.strip()[-800:]}")
    from .publish import write_upload_info
    thumb, info = write_upload_info(script, out, resolver)
    log(f"縮圖：{thumb}　上傳文字：{info}")
    tick()
    log(f"完成：{mp4}（影片 {t:.2f} 秒，音訊 {audio_len:.2f} 秒）")
    return mp4
