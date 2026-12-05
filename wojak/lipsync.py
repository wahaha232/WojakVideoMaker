"""嘴巴開合動畫：依台詞長度產生固定的開合節奏（不需要音素或音訊分析）。

曲線完全由文字與時間決定，同一份劇情每次算圖結果一致：
- 標點、空白：閉嘴
- 驚嘆號、問號：張到最大
- 其他字：依字元雜湊決定張嘴幅度，相鄰影格交替開／閉
"""
from __future__ import annotations

import hashlib

FPS = 10.0
OPEN = 0.0


def amplitude(ch: str) -> float:
    if ch in "！!？?":
        return 1.0
    if ch.isspace() or ch in "，,、。.；;：:…—「」『』（）()":
        return 0.0
    h = hashlib.md5(ch.encode("utf-8")).digest()[0]
    return 0.45 + 0.55 * (h / 255.0)


def states(text: str, duration: float, fps: float = FPS) -> list[tuple[float, float]]:
    """回傳 [(距離開始的秒數, 張嘴幅度 0～1)]，每格 fps 分之一秒。"""
    if duration <= 0:
        return [(0.0, OPEN)]
    n = max(1, int(round(duration * fps)))
    chars = [c for c in text if not c.isspace()] or ["a"]
    out: list[tuple[float, float]] = []
    for i in range(n):
        ch = chars[min(len(chars) - 1, i * len(chars) // n)]
        out.append((i / fps, 0.0 if i % 2 else amplitude(ch)))
    return out


def runs(text: str, start: float, end: float, fps: float = FPS) -> list[tuple[float, float, float]]:
    """把開合曲線合併成 [(開始, 結束, 幅度)]，連續相同幅度只算一段。"""
    if end <= start:
        return []
    merged: list[tuple[float, float, float]] = []
    pts = states(text, end - start, fps)
    for k, (off, s) in enumerate(pts):
        a = start + off
        b = start + pts[k + 1][0] if k + 1 < len(pts) else end
        b = min(b, end)
        if merged and merged[-1][2] == s:
            merged[-1] = (merged[-1][0], b, s)
        else:
            merged.append((a, b, s))
    return merged
