"""劇情 YAML 的格式定義、讀取與檢查。

格式（範例見 examples/第一天上班.yaml）：

title: 影片標題（必填）
characters:                 # 角色表（必填，至少一個）
  <角色代號>:
    asset: 素材名稱          # 必填，對應素材庫或暫用圖（例如 doomer、chad）
    voice: edge-tts 聲音     # 選填，預設 zh-CN-YunxiNeural
    name: 顯示名稱           # 選填，預設等於角色代號
    mouth: true              # 選填，台詞播放時嘴巴開合；也可寫 [x, y] 指定位置（0～100）
scenes:                     # 場景列表（必填，至少一個）
  - type: card              # 字卡：純文字畫面
    text: 主文字            # 必填
    subtext: 副標           # 選填
    background: 背景         # 選填
    duration: 秒數          # 選填，預設 2.5（沒有配音時使用）
  - type: dialog            # 對話：角色＋對話框
    background: office      # 選填
    lines:                  # 必填，至少一句
      - who: 角色代號        # 必填，必須在 characters 裡
        emotion: 表情        # 選填，預設 neutral
        text: 台詞           # 必填
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

# zh-TW-YunJheNeural（台灣男聲）2026-11-24 實測只成功 1/6，暫時改用 zh-CN-YunxiNeural
DEFAULT_VOICE = "zh-CN-YunxiNeural"
DEFAULT_CARD_DURATION = 2.5
EMOTIONS = ("neutral", "smile", "cry", "angry", "smug", "sad", "shock")
SCENE_TYPES = ("card", "dialog")
# LLM 常寫出的表情同義詞 → 支援的表情
EMOTION_ALIASES = {
    "happy": "smile", "joy": "smile", "laugh": "smile", "smiling": "smile", "excited": "smile",
    "crying": "cry", "tears": "cry", "sob": "cry",
    "mad": "angry", "rage": "angry", "furious": "angry", "annoyed": "angry",
    "tired": "sad", "depressed": "sad", "upset": "sad", "worried": "sad", "bored": "sad",
    "surprised": "shock", "shocked": "shock", "scared": "shock", "afraid": "shock", "confused": "shock",
    "smirk": "smug", "proud": "smug", "confident": "smug",
    "calm": "neutral", "normal": "neutral", "default": "neutral",
}


class ScriptError(Exception):
    """劇情格式錯誤，errors 是所有問題的清單。"""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("劇情格式有 %d 個問題：\n- " % len(errors) + "\n- ".join(errors))


@dataclass
class Character:
    key: str
    asset: str
    voice: str = DEFAULT_VOICE
    name: str = ""
    mouth: tuple[float, float] | None = None   # 嘴巴位置（角色圖寬高的百分比）


@dataclass
class Line:
    who: str
    text: str
    emotion: str = "neutral"


@dataclass
class Scene:
    type: str
    background: str | None = None
    text: str = ""
    subtext: str = ""
    duration: float = DEFAULT_CARD_DURATION
    lines: list[Line] = field(default_factory=list)


@dataclass
class Script:
    title: str
    characters: dict[str, Character]
    scenes: list[Scene]


def _is_text(v) -> bool:
    """文字欄位容錯：YAML 把 title／台詞寫成數字（例如 2026）也轉成字串接受。"""
    return isinstance(v, (str, int, float)) and not isinstance(v, bool) and str(v).strip() != ""


def _parse_mouth(v, where: str, errors: list[str]) -> tuple[float, float] | None:
    """mouth 欄位：true＝預設位置、[x, y]＝自訂位置（角色圖寬高百分比）、false＝關閉。"""
    if v is None or v is False:
        return None
    if v is True:
        return (50.0, 65.0)
    if (isinstance(v, (list, tuple)) and len(v) == 2
            and all(isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= 100 for x in v)):
        return (float(v[0]), float(v[1]))
    errors.append(f"{where} 的 mouth 必須是 true／false 或 [x, y]（0～100 的位置百分比）")
    return None


def parse_script(data) -> Script:
    """把 YAML 讀出來的資料轉成 Script；有任何問題就丟 ScriptError（一次列出全部問題）。"""
    errors: list[str] = []
    if not isinstance(data, dict):
        raise ScriptError(["最外層必須是對照表（title / characters / scenes）"])

    for k in data:
        if k not in ("title", "characters", "scenes"):
            errors.append(f"不認識的欄位「{k}」（只能有 title、characters、scenes）")

    title = data.get("title")
    if not _is_text(title):
        errors.append("缺少 title（影片標題）")
        title = ""

    characters: dict[str, Character] = {}
    declared: set[str] = set()  # 宣告過的角色代號（就算格式有錯也算，避免連帶誤報）
    raw_chars = data.get("characters")
    if not isinstance(raw_chars, dict) or not raw_chars:
        errors.append("characters 必須是角色表，而且至少要有一個角色")
    else:
        declared = {str(k) for k in raw_chars}
        for key, c in raw_chars.items():
            where = f"角色「{key}」"
            if not isinstance(c, dict):
                errors.append(f"{where} 必須是對照表（asset / voice / name）")
                continue
            for k in c:
                if k not in ("asset", "voice", "name", "mouth"):
                    errors.append(f"{where} 有不認識的欄位「{k}」")
            if not _is_text(c.get("asset")):
                errors.append(f"{where} 缺少 asset（素材名稱）")
                continue
            voice = c.get("voice", DEFAULT_VOICE)
            if not _is_text(voice):
                errors.append(f"{where} 的 voice 必須是文字")
                voice = DEFAULT_VOICE
            name = c.get("name", key)
            voice = re.sub(r"\s*[（(].*$", "", str(voice)).strip()  # 去掉提示詞範本裡的「（女）」說明
            mouth = _parse_mouth(c.get("mouth"), where, errors)
            characters[str(key)] = Character(str(key), str(c["asset"]).strip(), voice,
                                             str(name).strip() if _is_text(name) else str(key), mouth)

    scenes: list[Scene] = []
    raw_scenes = data.get("scenes")
    if not isinstance(raw_scenes, list) or not raw_scenes:
        errors.append("scenes 必須是清單，而且至少要有一個場景")
        raw_scenes = []

    for i, s in enumerate(raw_scenes, 1):
        where = f"第 {i} 個場景"
        if not isinstance(s, dict):
            errors.append(f"{where} 必須是對照表")
            continue
        stype = s.get("type")
        if stype not in SCENE_TYPES:
            errors.append(f"{where} 的 type 必須是 {' / '.join(SCENE_TYPES)}（目前是「{stype}」）")
            continue
        bg = s.get("background")
        if bg is not None and not _is_text(bg):
            errors.append(f"{where} 的 background 必須是文字")
            bg = None
        bg = str(bg).strip() if bg is not None else None

        if stype == "card":
            allowed = ("type", "text", "subtext", "background", "duration")
            for k in s:
                if k not in allowed:
                    errors.append(f"{where}（card）有不認識的欄位「{k}」")
            if not _is_text(s.get("text")):
                errors.append(f"{where}（card）缺少 text")
                continue
            dur = s.get("duration", DEFAULT_CARD_DURATION)
            if (isinstance(dur, bool) or not isinstance(dur, (int, float)) or not math.isfinite(dur)
                    or not (0.5 <= dur <= 30)):
                errors.append(f"{where}（card）的 duration 必須是 0.5～30 的秒數")
                dur = DEFAULT_CARD_DURATION
            sub = s.get("subtext", "")
            scenes.append(Scene("card", bg, text=str(s["text"]).strip(),
                                subtext=str(sub).strip() if _is_text(sub) else "", duration=float(dur)))
        else:
            for k in s:
                if k not in ("type", "background", "lines"):
                    errors.append(f"{where}（dialog）有不認識的欄位「{k}」")
            raw_lines = s.get("lines")
            if not isinstance(raw_lines, list) or not raw_lines:
                errors.append(f"{where}（dialog）的 lines 必須是清單，而且至少要有一句")
                continue
            lines: list[Line] = []
            for j, ln in enumerate(raw_lines, 1):
                lw = f"{where} 第 {j} 句"
                if not isinstance(ln, dict):
                    errors.append(f"{lw} 必須是對照表（who / emotion / text）")
                    continue
                for k in ln:
                    if k not in ("who", "emotion", "text"):
                        errors.append(f"{lw} 有不認識的欄位「{k}」")
                who = ln.get("who")
                if not _is_text(who):
                    errors.append(f"{lw} 缺少 who（說話的角色）")
                    continue
                who = str(who).strip()
                if declared and who not in declared:
                    errors.append(f"{lw} 的角色「{who}」不在 characters 裡")
                emo = str(ln.get("emotion", "neutral")).strip().lower()
                emo = EMOTION_ALIASES.get(emo, emo)
                if emo not in EMOTIONS:
                    errors.append(f"{lw} 的表情「{emo}」不支援（可用：{', '.join(EMOTIONS)}）")
                    emo = "neutral"
                if not _is_text(ln.get("text")):
                    errors.append(f"{lw} 缺少 text（台詞）")
                    continue
                lines.append(Line(who, str(ln["text"]).strip(), emo))
            scenes.append(Scene("dialog", bg, lines=lines))

    if errors:
        raise ScriptError(errors)
    return Script(str(title).strip(), characters, scenes)


def load_script_text(text: str) -> Script:
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        pos = f"（第 {mark.line + 1} 行第 {mark.column + 1} 欄附近）" if mark else ""
        raise ScriptError([f"YAML 語法錯誤{pos}：{getattr(e, 'problem', e)}"]) from None
    return parse_script(data)


def load_script(path: str | Path) -> Script:
    return load_script_text(Path(path).read_text(encoding="utf-8-sig"))
