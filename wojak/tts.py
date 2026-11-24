"""edge-tts 配音：每句台詞一個 WAV（24kHz 單聲道 16-bit），並取得逐句時間點。

配音結果依「聲音＋文字」快取在 assets/cache/tts，同樣的台詞不會重複呼叫網路。
注意：edge-tts 不是微軟官方 API，需要網路，之後可能失效（備案：Piper 離線 TTS）。
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import subprocess
import time
import wave
from dataclasses import dataclass
from pathlib import Path

import edge_tts
import imageio_ffmpeg

SAMPLE_RATE = 24000
RETRIES = 3
CACHE_DIR = Path(__file__).resolve().parent.parent / "assets" / "cache" / "tts"


@dataclass
class Speech:
    wav: Path
    duration: float                                  # 秒
    sentences: list[tuple[float, float, str]]        # (開始秒, 結束秒, 文字)，相對於這句的開頭


def ffmpeg_exe() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


async def _synthesize(text: str, voice: str, mp3: Path) -> list[dict]:
    comm = edge_tts.Communicate(text, voice, boundary="SentenceBoundary")
    marks: list[dict] = []
    with open(mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] in ("SentenceBoundary", "WordBoundary"):
                marks.append({"offset": chunk["offset"], "duration": chunk["duration"], "text": chunk["text"]})
    return marks


def speak(text: str, voice: str, cache_dir: Path = CACHE_DIR) -> Speech:
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(f"{voice}\n{text}".encode("utf-8")).hexdigest()[:16]
    wav = cache_dir / f"{key}.wav"
    meta = cache_dir / f"{key}.json"
    if not (wav.exists() and meta.exists()):
        mp3 = cache_dir / f"{key}.mp3"
        # edge-tts 偶爾會沒回傳音訊（重試通常就好）；另外實測有少數「聲音＋文字」組合固定失敗
        # （例：zh-TW-YunJheNeural 念「領薪水」），這種情況只能改字或換聲音。
        last_err: Exception | None = None
        for attempt in range(RETRIES):
            try:
                marks = asyncio.run(_synthesize(text, voice, mp3))
                break
            except Exception as e:
                last_err = e
                time.sleep(1.0 * (attempt + 1))
        else:
            mp3.unlink(missing_ok=True)
            raise RuntimeError(f"配音失敗（聲音 {voice}，台詞「{text}」，重試 {RETRIES} 次）：{last_err}。"
                               "請確認網路連線；如果網路正常，可能是這個聲音念不了這句，請換個說法或換聲音。") from last_err
        if not mp3.exists() or mp3.stat().st_size == 0:
            raise RuntimeError(f"配音失敗（聲音 {voice}）：沒有收到音訊")
        subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(mp3),
                        "-ac", "1", "-ar", str(SAMPLE_RATE), "-sample_fmt", "s16", str(wav)], check=True)
        mp3.unlink()
        meta.write_text(json.dumps(marks, ensure_ascii=False), encoding="utf-8")
    marks = json.loads(meta.read_text(encoding="utf-8"))
    dur = wav_duration(wav)
    sentences = []
    for m in marks:  # 時間單位是 100 奈秒
        start = m["offset"] / 1e7
        end = min((m["offset"] + m["duration"]) / 1e7, dur)
        if m["text"].strip():
            sentences.append((start, end, m["text"].strip()))
    if not sentences:
        sentences = [(0.0, dur, text)]
    return Speech(wav, dur, sentences)


def write_wav(path: Path, pieces: list[tuple[str, object]]) -> float:
    """把 ('silence', 秒數) 和 ('wav', 路徑) 依序接成一個 WAV，回傳總秒數。"""
    total = 0
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        for kind, val in pieces:
            if kind == "silence":
                n = int(round(float(val) * SAMPLE_RATE))
                out.writeframes(b"\x00\x00" * n)
                total += n
            else:
                with wave.open(str(val), "rb") as w:
                    if w.getframerate() != SAMPLE_RATE or w.getnchannels() != 1 or w.getsampwidth() != 2:
                        raise ValueError(f"音訊格式不符：{val}")
                    data = w.readframes(w.getnframes())
                    out.writeframes(data)
                    total += w.getnframes()
    return total / SAMPLE_RATE
