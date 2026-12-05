"""edge-tts 配音：每句台詞一個 WAV（24kHz 單聲道 16-bit），並取得逐句時間點。

配音結果依「聲音＋文字」快取在 assets/cache/tts，同樣的台詞不會重複呼叫網路。
注意：edge-tts 不是微軟官方 API，需要網路，之後可能失效（備案：Piper 離線 TTS）。
"""
from __future__ import annotations

from . import paths, proc, voices

import asyncio
import hashlib
import json
import os
import subprocess
import threading
import time
import uuid
import wave
import weakref
from dataclasses import dataclass
from pathlib import Path

import edge_tts
import imageio_ffmpeg

SAMPLE_RATE = 24000
RETRIES = 3
YUNJHE_VOICE = "zh-TW-YunJheNeural"       # 台灣男聲，實測常失敗
FALLBACK_VOICE = "zh-CN-YunxiNeural"      # YunJhe 失敗時自動改用
CACHE_DIR = paths.CACHE_DIR / "tts"
_cache_locks: "weakref.WeakValueDictionary[str, threading.Lock]" = weakref.WeakValueDictionary()
_cache_locks_guard = threading.Lock()


def _cache_lock(key: str) -> threading.Lock:
    with _cache_locks_guard:
        lock = _cache_locks.get(key)
        if lock is None:
            lock = threading.Lock()
            _cache_locks[key] = lock
        return lock


def _replace_with_retry(src: Path, dst: Path, attempts: int = 8) -> None:
    for i in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i + 1 == attempts:
                raise
            time.sleep(0.05 * (i + 1))


@dataclass
class Speech:
    wav: Path
    duration: float                                  # 秒
    sentences: list[tuple[float, float, str]]        # (開始秒, 結束秒, 文字)，相對於這句的開頭
    voice_used: str = ""                             # 實際使用的聲音（可能是備援）


def ffmpeg_exe() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


async def _synthesize(text: str, voice: str, mp3: Path) -> list[dict]:
    base_voice, rate, pitch = voices.resolve_voice(voice)
    comm = edge_tts.Communicate(text, base_voice, rate=rate, pitch=pitch, boundary="SentenceBoundary")
    marks: list[dict] = []
    with open(mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] in ("SentenceBoundary", "WordBoundary"):
                marks.append({"offset": chunk["offset"], "duration": chunk["duration"], "text": chunk["text"]})
    return marks


def _synthesize_retry(text: str, voice: str, mp3: Path) -> list[dict]:
    last_err: Exception | None = None
    for attempt in range(RETRIES):
        try:
            return asyncio.run(_synthesize(text, voice, mp3))
        except Exception as e:
            last_err = e
            if attempt + 1 < RETRIES:
                time.sleep(1.0 * (attempt + 1))
    mp3.unlink(missing_ok=True)
    raise RuntimeError(f"配音失敗（聲音 {voice}，台詞「{text}」，重試 {RETRIES} 次）：{last_err}。"
                       "請確認網路連線；如果網路正常，可能是這個聲音念不了這句，請換個說法或換聲音。") from last_err


def speak(text: str, voice: str, cache_dir: Path = CACHE_DIR) -> Speech:
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(f"{voice}\n{text}".encode("utf-8")).hexdigest()[:16]
    with _cache_lock(key):
        return _speak_cached(text, voice, cache_dir, key)


def _speak_cached(text: str, voice: str, cache_dir: Path, key: str) -> Speech:
    wav = cache_dir / f"{key}.wav"
    meta = cache_dir / f"{key}.json"
    used_voice = voice
    marks: list[dict] | None = None
    if wav.exists() and meta.exists():
        try:
            raw = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = None
        if isinstance(raw, dict):                      # 新版：記錄實際使用的聲音
            marks = raw.get("marks", [])
            used_voice = raw.get("voice", voice)
        elif isinstance(raw, list):                    # 舊版：只有 marks 陣列
            marks = raw
        if marks is not None:
            try:                                       # 快取 WAV 損壞就重新產生
                if wav_duration(wav) <= 0:
                    marks = None
            except Exception:
                marks = None
    if marks is None:
        # 同一個 key 可能被多個執行緒同時產生（算圖＋試聽）；先寫到各自的暫存檔，
        # 完成後再用 os.replace() 原子替換，避免讀到寫到一半的檔案。
        token = f"{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex}"
        tmp_mp3 = cache_dir / f"{key}.{token}.tmp.mp3"
        tmp_wav = cache_dir / f"{key}.{token}.tmp.wav"
        tmp_meta = cache_dir / f"{key}.{token}.tmp.json"
        try:
            # edge-tts 偶爾會沒回傳音訊（重試通常就好）；另外實測有少數「聲音＋文字」組合固定失敗
            # （例：zh-TW-YunJheNeural 念「領薪水」），這種情況只能改字或換聲音。
            try:
                marks = _synthesize_retry(text, voice, tmp_mp3)
            except Exception:
                if voice != YUNJHE_VOICE:
                    raise
                try:
                    marks = _synthesize_retry(text, FALLBACK_VOICE, tmp_mp3)
                    used_voice = FALLBACK_VOICE
                except Exception as fallback_err:
                    raise RuntimeError(f"配音失敗（聲音 {voice} 重試 {RETRIES} 次，備援 {FALLBACK_VOICE} 也失敗）："
                                       f"台詞「{text}」。請確認網路連線。") from fallback_err
            if not tmp_mp3.exists() or tmp_mp3.stat().st_size == 0:
                raise RuntimeError(f"配音失敗（聲音 {used_voice}）：沒有收到音訊")
            subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(tmp_mp3),
                            "-ac", "1", "-ar", str(SAMPLE_RATE), "-sample_fmt", "s16", str(tmp_wav)], check=True,
                           **proc.no_window_kwargs())
            # wav 先就緒，最後才發布 json；讀取端只要看到 json 就一定有完整的 wav。
            _replace_with_retry(tmp_wav, wav)
            tmp_mp3.unlink(missing_ok=True)
            tmp_meta.write_text(json.dumps({"voice": used_voice, "marks": marks}, ensure_ascii=False),
                                encoding="utf-8")
            _replace_with_retry(tmp_meta, meta)
        finally:
            for p in (tmp_mp3, tmp_wav, tmp_meta):
                p.unlink(missing_ok=True)
    dur = wav_duration(wav)
    sentences = []
    for m in marks:  # 時間單位是 100 奈秒
        start = m["offset"] / 1e7
        end = min((m["offset"] + m["duration"]) / 1e7, dur)
        if m["text"].strip():
            sentences.append((start, end, m["text"].strip()))
    if not sentences:
        sentences = [(0.0, dur, text)]
    return Speech(wav, dur, sentences, used_voice)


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
