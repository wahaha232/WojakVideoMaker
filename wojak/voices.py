"""Wojak 語音包與開源音效庫管理。

提供：
1. 擴充的 edge-tts 語音清單（繁中、簡中、粵語、東北／陝西地方腔、英日語迷因常用聲線）
2. Wojak 角色語音預設（preset:doomer、preset:chad、preset:soyjak 等），透過語速與音高做出角色差異
3. 開源迷因／CC0 音效包下載（assets/sfx/）
"""
from __future__ import annotations

import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import paths

SFX_DIR = paths.APP_DIR / "assets" / "sfx"


@dataclass(frozen=True)
class VoicePreset:
    key: str          # 例如 "preset:doomer"
    label: str        # 介面顯示名稱
    base_voice: str   # 實際送給 edge-tts 的語音代號
    rate: str = "+0%"
    pitch: str = "+0Hz"


# Wojak 角色語音預設（透過 edge-tts 語速／音高調校）
WOJAK_PRESETS: tuple[VoicePreset, ...] = (
    VoicePreset("preset:doomer",      "Wojak 語音包｜低沉厭世 Doomer",   "zh-CN-YunjianNeural",          "-12%", "-8Hz"),
    VoicePreset("preset:chad",        "Wojak 語音包｜沉穩低音 Chad",     "zh-CN-YunyangNeural",          "-8%",  "-12Hz"),
    VoicePreset("preset:soyjak",      "Wojak 語音包｜激動高音 Soyjak",   "zh-CN-YunxiNeural",            "+18%", "+12Hz"),
    VoicePreset("preset:boomer",      "Wojak 語音包｜老成慢速 Boomer",   "zh-CN-YunjianNeural",          "-18%", "-15Hz"),
    VoicePreset("preset:zoomer",      "Wojak 語音包｜快速輕快 Zoomer",   "zh-CN-YunxiaNeural",           "+20%", "+6Hz"),
    VoicePreset("preset:npc",         "Wojak 語音包｜平淡機械 NPC",      "zh-CN-YunxiNeural",            "+0%",  "-4Hz"),
    VoicePreset("preset:doomer_girl", "Wojak 語音包｜冷淡厭世女",        "zh-TW-HsiaoYuNeural",          "-10%", "-6Hz"),
    VoicePreset("preset:trad_wife",   "Wojak 語音包｜溫柔女聲 TradWife", "zh-TW-HsiaoChenNeural",        "-5%",  "+2Hz"),
    VoicePreset("preset:boss",        "Wojak 語音包｜威嚴主管 Boss",     "zh-CN-YunyangNeural",          "+5%",  "-10Hz"),
    VoicePreset("preset:dongbei",     "Wojak 語音包｜東北吐槽",          "zh-CN-liaoning-XiaobeiNeural", "+10%", "+0Hz"),
    VoicePreset("preset:narrator",    "Wojak 語音包｜紀錄片旁白",        "zh-CN-YunyangNeural",          "-5%",  "-6Hz"),
)

PRESET_MAP: dict[str, VoicePreset] = {p.key: p for p in WOJAK_PRESETS}

# 標準神經語音清單（繁中、簡中、地方腔、香港、英日語）
STANDARD_VOICES: tuple[tuple[str, str], ...] = (
    ("zh-TW-HsiaoChenNeural",        "台灣 女 曉臻"),
    ("zh-TW-HsiaoYuNeural",          "台灣 女 曉雨"),
    ("zh-TW-YunJheNeural",           "台灣 男 雲哲（目前不穩定）"),
    ("zh-CN-YunxiNeural",            "大陸 男 雲希"),
    ("zh-CN-YunjianNeural",          "大陸 男 雲健"),
    ("zh-CN-YunyangNeural",          "大陸 男 雲揚（新聞）"),
    ("zh-CN-YunxiaNeural",           "大陸 男 少年 雲夏"),
    ("zh-CN-XiaoxiaoNeural",         "大陸 女 曉曉"),
    ("zh-CN-XiaoyiNeural",           "大陸 女 曉伊"),
    ("zh-CN-liaoning-XiaobeiNeural", "東北話 女 曉北"),
    ("zh-CN-shaanxi-XiaoniNeural",   "陝西話 女 曉妮"),
    ("zh-HK-WanLungNeural",          "香港 男 雲龍"),
    ("zh-HK-HiuGaaiNeural",          "香港 女 曉佳"),
    ("zh-HK-HiuMaanNeural",          "香港 女 曉曼"),
    ("en-US-GuyNeural",              "美式英文 男 Guy"),
    ("en-US-ChristopherNeural",      "美式英文 男低音 Christopher"),
    ("en-US-JennyNeural",            "美式英文 女 Jenny"),
    ("ja-JP-KeitaNeural",            "日文 男 圭太"),
    ("ja-JP-NanamiNeural",           "日文 女 七海"),
)

# 介面下拉選單用的完整清單：(voice_id, label)
VOICE_OPTIONS: list[tuple[str, str]] = (
    [(p.key, p.label) for p in WOJAK_PRESETS] + list(STANDARD_VOICES)
)


def resolve_voice(voice_spec: str) -> tuple[str, str, str]:
    """把角色設定的 voice 字串解析成 (base_voice, rate, pitch)。"""
    spec = (voice_spec or "").strip()
    preset = PRESET_MAP.get(spec)
    if preset is not None:
        return preset.base_voice, preset.rate, preset.pitch
    return spec, "+0%", "+0Hz"


# 開源迷因與 CC0 音效包來源
OPEN_SOURCE_SFX_SOURCES = {
    "meme": {
        "repo": "https://github.com/Thijzert123/meme-soundboard",
        "license": "MIT License",
        "base_url": "https://raw.githubusercontent.com/Thijzert123/meme-soundboard/HEAD/assets/meme_soundboard/soundboard/",
        "files": [
            "airhorn.wav", "ba_dum_tss.wav", "crickets.wav", "fortnite_death.wav",
            "get_out.wav", "hog_rider.wav", "indian_music.wav", "metal_pipe.wav",
            "sad_violin.wav", "scream.wav", "vine_boom.wav", "your_phone_ringing.wav",
        ],
    },
    "cc0": {
        "repo": "https://github.com/lavenderdotpet/CC0-Public-Domain-Sounds",
        "license": "CC0 1.0 Universal (Public Domain)",
        "base_url": "https://raw.githubusercontent.com/lavenderdotpet/CC0-Public-Domain-Sounds/HEAD/100-CC0-SFX/",
        "files": [
            "bell_01.ogg", "door_close_01.ogg", "door_open.ogg", "explosion.ogg",
            "glass_01.ogg", "gong_01.ogg", "hit_01.ogg", "hit_02.ogg",
        ],
    },
}


def list_sfx(sfx_dir: Path = SFX_DIR) -> list[Path]:
    """列出本地已安裝的音效檔。"""
    if not sfx_dir.exists():
        return []
    return sorted(p for p in sfx_dir.rglob("*") if p.is_file() and p.suffix.lower() in {".wav", ".mp3", ".ogg"})


def download_open_source_sfx(sfx_dir: Path = SFX_DIR, log=print) -> dict:
    """下載開源迷因（MIT）與 CC0 音效包到 assets/sfx/。已存在的檔案會跳過。"""
    sfx_dir.mkdir(parents=True, exist_ok=True)
    downloaded, skipped, failed = 0, 0, 0
    credit_lines = ["Open-Source Wojak / Meme SFX & Voice Pack Credits", ""]
    for group, info in OPEN_SOURCE_SFX_SOURCES.items():
        gdir = sfx_dir / group
        gdir.mkdir(parents=True, exist_ok=True)
        credit_lines += [
            f"[{group}/]",
            f"Source: {info['repo']}",
            f"License: {info['license']}",
            "Files: " + ", ".join(info["files"]),
            "",
        ]
        for name in info["files"]:
            dest = gdir / name
            if dest.exists() and dest.stat().st_size > 0:
                skipped += 1
                continue
            try:
                urllib.request.urlretrieve(info["base_url"] + name, dest)
                downloaded += 1
                log(f"已下載 {group}/{name}")
            except Exception as e:
                failed += 1
                dest.unlink(missing_ok=True)
                log(f"下載失敗 {group}/{name}：{e}")
    (sfx_dir / "CREDITS.txt").write_text("\n".join(credit_lines), encoding="utf-8")
    return {"downloaded": downloaded, "skipped": skipped, "failed": failed}
