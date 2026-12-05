"""完整算圖：劇情 → 畫面＋配音＋字幕 → MP4（1920x1080、30fps、H.264＋AAC）。

時間軸規則：
- card：沒有配音，顯示 duration 秒
- dialog：每句台詞顯示「配音長度＋LINE_GAP」秒；配音若有多個句子，字幕逐句切換
字幕直接畫進畫面（底部字幕列），另外輸出 .srt 方便上傳 YouTube。
"""
from __future__ import annotations

import os
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw

from . import compose, lipsync, paths, proc, tts
from .script import Script

FPS = 30
LINE_GAP = 0.4      # 每句台詞後的停頓（秒）
LEAD_IN = 0.15      # 每句台詞開口前的停頓（秒）


@dataclass
class Segment:
    image: Path
    start: float
    end: float


class RenderCancelled(Exception):
    """使用者中途取消算圖。"""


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


def concat_path(path: Path) -> str:
    """FFmpeg concat 清單裡的路徑：統一向斜線，並依 concat 規則跳脫單引號。"""
    return path.resolve().as_posix().replace("'", "'\\''")


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def render_video(script: Script, out_dir: str | Path, log: Callable[[str], None] = print,
                 progress: Callable[[int, int], None] | None = None, resolver=None,
                 burn_subtitles: bool = False, cancel_event: threading.Event | None = None) -> Path:
    """progress(完成步數, 總步數)：每個字卡、每句台詞各一步，最後 FFmpeg 一步。
    resolver：素材查找器（背景執行緒要傳自己建立的，SQLite 連線不能跨執行緒）。
    burn_subtitles：是否把台詞燒成底部字幕；關閉時對話框仍顯示台詞，SRT 照常輸出。
    cancel_event：設定後會在每句台詞前、合成前與 FFmpeg 執行中檢查並中止。
    字卡本來就會顯示文字，不會另外加底部字幕。"""
    out = Path(out_dir)
    total_steps = sum(1 if s.type == "card" else len(s.lines) for s in script.scenes) + 1
    step = 0

    def check_cancel():
        if cancel_event is not None and cancel_event.is_set():
            raise RenderCancelled("已取消算圖")

    def tick():
        nonlocal step
        step += 1
        if progress:
            progress(step, total_steps)

    frames_dir = out / "frames"
    if frames_dir.exists():                 # 重新算圖前清掉舊 frames，避免殘留檔誤導預覽／測試
        for old in frames_dir.glob("*.png"):
            old.unlink(missing_ok=True)
    frames_dir.mkdir(parents=True, exist_ok=True)
    segments: list[Segment] = []
    audio: list[tuple[str, object]] = []
    cues: list[tuple[float, float, str]] = []
    t = 0.0

    # 先並行產生所有配音（最多 3 句），網路延遲不再逐句線性疊加；
    # 時間軸與 SRT 仍照原順序在下面組裝。
    jobs = [(i, j, line.text, script.characters[line.who].voice)
            for i, scene in enumerate(script.scenes, 1) if scene.type == "dialog"
            for j, line in enumerate(scene.lines, 1)]
    speeches: dict[tuple[int, int], tts.Speech] = {}
    if jobs:
        log(f"配音中（{len(jobs)} 句，最多 3 句並行）……")
        check_cancel()
        workers = min(3, len(jobs))
        ex = ThreadPoolExecutor(max_workers=workers)
        futures = [ex.submit(tts.speak, text, voice) for _i, _j, text, voice in jobs]
        try:
            for fut, (i, j, _text, _voice) in zip(futures, jobs):
                while not fut.done():
                    if cancel_event is not None and cancel_event.is_set():
                        raise RenderCancelled("已取消算圖")
                    time.sleep(0.05)
                speeches[(i, j)] = fut.result()
        except BaseException:
            for f in futures:
                f.cancel()
            ex.shutdown(wait=False, cancel_futures=True)
            raise
        ex.shutdown(wait=True)

    for i, scene in enumerate(script.scenes, 1):
        check_cancel()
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
            check_cancel()
            ch = script.characters[line.who]
            sp = speeches[(i, j)]
            if sp.voice_used and sp.voice_used != ch.voice:
                log(f"場景 {i} 第 {j} 句（{ch.name}）改用備援聲音 {sp.voice_used}（原 {ch.voice} 失敗）")
            base = compose.render_dialog_line(script, scene, j - 1, resolver=resolver)
            line_len = LEAD_IN + sp.duration + LINE_GAP
            # 字幕逐句：每句從自己的開始到下一句開始（最後一句到這行結束）
            sents = sp.sentences
            spans = []
            first_start = sents[0][0] if sents else 0.0
            lead_end = t + LEAD_IN + first_start
            speech_end = t + LEAD_IN + (sents[-1][1] if sents else 0.0)
            for k, (s_start, s_end, s_text) in enumerate(sents):
                # 第一句字幕從 LEAD_IN（加上第一句自己的 offset）結束後才出現；
                # 前面另放一張沒有字幕的畫面，不要讓字幕比配音早出現。
                seg_start = lead_end if k == 0 else (t + LEAD_IN + s_start)
                seg_end = t + LEAD_IN + sents[k + 1][0] if k + 1 < len(sents) else t + line_len
                spans.append((seg_start, seg_end, t + LEAD_IN + s_start,
                              min(seg_end, t + LEAD_IN + s_end + 0.3), s_text))
            if not spans:                       # 沒有句子資料：整句一張圖，避免時間軸漏格
                p = frames_dir / f"scene{i:02d}_line{j:02d}.png"
                base.save(p)
                segments.append(Segment(p, t, t + line_len))
            elif ch.mouth is not None:
                # 嘴巴動畫：依台詞節奏把一句切成多張小畫面（同一句字幕照樣蓋在每張上）
                cues.extend((c0, c1, s_text) for _a, _b, c0, c1, s_text in spans)
                if lead_end > t:
                    lead = frames_dir / f"scene{i:02d}_line{j:02d}_lead.png"
                    compose.render_dialog_line(script, scene, j - 1, resolver=resolver, mouth=0.0).save(lead)
                    segments.append(Segment(lead, t, lead_end))
                for k, (seg_start, seg_end, _c0, _c1, s_text) in enumerate(spans):
                    anim_end = min(seg_end, speech_end)
                    parts = [(a, b, s) for a, b, s in lipsync.runs(s_text, seg_start, anim_end)]
                    if seg_end > anim_end:
                        parts.append((anim_end, seg_end, 0.0))
                    mouth_cache: dict[float, Path] = {}
                    for m, (a, b, openness) in enumerate(parts):
                        check_cancel()
                        key = round(openness, 3)
                        p = mouth_cache.get(key)
                        if p is None:
                            frame = compose.render_dialog_line(script, scene, j - 1, resolver=resolver,
                                                               mouth=openness)
                            if burn_subtitles:
                                frame = draw_subtitle(frame, s_text)
                            p = frames_dir / f"scene{i:02d}_line{j:02d}_{k + 1:02d}_{m + 1:02d}.png"
                            frame.save(p)
                            mouth_cache[key] = p
                        segments.append(Segment(p, a, b))
            elif burn_subtitles:
                if lead_end > t:
                    lead = frames_dir / f"scene{i:02d}_line{j:02d}_lead.png"
                    base.save(lead)
                    segments.append(Segment(lead, t, lead_end))
                for k, (seg_start, seg_end, cue_start, cue_end, s_text) in enumerate(spans):
                    p = frames_dir / f"scene{i:02d}_line{j:02d}_{k + 1:02d}.png"
                    draw_subtitle(base, s_text).save(p)
                    segments.append(Segment(p, seg_start, seg_end))
                    cues.append((cue_start, cue_end, s_text))
            else:
                # 不燒字幕時整句只有一張圖，不需為每個 sentence 重複存相同的 PNG
                p = frames_dir / f"scene{i:02d}_line{j:02d}.png"
                base.save(p)
                segments.append(Segment(p, t, t + line_len))
                cues.extend((cue_start, cue_end, s_text) for _ss, _se, cue_start, cue_end, s_text in spans)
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
        rows.append(f"file '{concat_path(seg.image)}'\nduration {(f1 - f0) / FPS:.6f}\n")
    rows.append(f"file '{concat_path(segments[-1].image)}'\n")  # concat 格式要求最後一張再列一次
    lst.write_text("".join(rows), encoding="utf-8")

    title = paths.safe_slug(script.title, fallback=out.name)
    mp4 = out / f"{title}.mp4"
    tmp_mp4 = out / f".{title}.tmp.mp4"      # 先寫暫存檔，成功才換成正式檔（取消不留半成品）
    cmd = [tts.ffmpeg_exe(), "-y", "-loglevel", "error",
           "-f", "concat", "-safe", "0", "-i", str(lst),
           "-i", str(wav_path),
           "-vf", f"fps={FPS},format=yuv420p",
           "-c:v", "libx264", "-preset", "medium", "-tune", "stillimage", "-crf", "20",
           "-c:a", "aac", "-b:a", "160k",
           "-t", f"{t:.3f}", "-movflags", "+faststart", str(tmp_mp4)]
    log("FFmpeg 合成中……")
    check_cancel()
    proc_ff = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                               encoding="utf-8", errors="replace", **proc.no_window_kwargs())
    while True:
        try:
            _out, err = proc_ff.communicate(timeout=0.2)
            break
        except subprocess.TimeoutExpired:
            if cancel_event is not None and cancel_event.is_set():
                proc_ff.terminate()
                try:
                    proc_ff.wait(3)
                except subprocess.TimeoutExpired:
                    proc_ff.kill()
                    proc_ff.wait()
                tmp_mp4.unlink(missing_ok=True)
                raise RenderCancelled("已取消算圖")
    if proc_ff.returncode != 0:
        tmp_mp4.unlink(missing_ok=True)
        raise RuntimeError(f"FFmpeg 失敗：{(err or '').strip()[-800:]}")
    os.replace(tmp_mp4, mp4)
    try:
        from .publish import write_upload_info
        thumb, info = write_upload_info(script, out, resolver)
        log(f"縮圖：{thumb}　上傳文字：{info}")
    except Exception as e:
        # 影片已經完成；縮圖／上傳文字失敗不應該把整次算圖判定為失敗
        log(f"縮圖／上傳文字產生失敗（影片仍可正常使用）：{e}")
    tick()
    log(f"完成：{mp4}（影片 {t:.2f} 秒，音訊 {audio_len:.2f} 秒）")
    return mp4
