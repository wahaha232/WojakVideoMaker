"""Hugging Face 資料集 clayshoaf/Wojaks 的部分下載器。

只下載使用者同意的 22 個分類；預設**不限制總量**（2026-11-27 使用者指示）。
下載前一定先執行 plan() 算出大小；實際下載的檔案清單寫進 assets/library/download_log.json。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import time
import urllib.parse
import urllib.request
from pathlib import Path, PurePosixPath

from .library import ROOT, Library

REPO = "clayshoaf/Wojaks"
API = f"https://huggingface.co/api/datasets/{REPO}/tree/main/"
RESOLVE = f"https://huggingface.co/datasets/{REPO}/resolve/main/"
UA = {"User-Agent": "WojakVideoMaker/0.1"}

# 同意的分類 → (角色, 預設表情, 額外標籤)
APPROVED: dict[str, tuple[str, str, str]] = {
    "5_Crying_Wojak":    ("wojak", "cry", "crying"),
    "5_Feels_Good":      ("wojak", "smile", "feels good"),
    "5_Front_Wojak":     ("wojak", "neutral", "front"),
    "5_Tired_Wojak":     ("wojak", "sad", "tired"),
    "5_Withered_Wojak":  ("wojak", "sad", "withered"),
    "5_Handsome_Wojak":  ("wojak", "smug", "handsome"),
    "5_Doomer":          ("doomer", "neutral", ""),
    "5_Doomer_Girl":     ("doomer_girl", "neutral", "girl"),
    "5_Bloomer":         ("bloomer", "smile", ""),
    "5_Boomer":          ("boomer", "neutral", ""),
    "5_Zoomer":          ("zoomer", "neutral", ""),
    "4_Yes_Chad":        ("chad", "smug", "yes chad"),
    "5_Grey_Chad":       ("chad", "neutral", "grey"),
    "5_NPC":             ("npc", "neutral", ""),
    "5_Soyjak":          ("soyjak", "shock", ""),
    "5_Smugjak":         ("wojak", "smug", "smugjak"),
    "5_Brainlet":        ("brainlet", "neutral", ""),
    "5_Brainiak":        ("brainiak", "neutral", ""),
    "5_Rage":            ("wojak", "angry", "rage"),
    "5_Grug":            ("grug", "neutral", ""),
    "5_Yes_Honey":       ("yes_honey", "smile", "honey"),
    "5_Trad_Wife":       ("trad_wife", "neutral", "wife"),
    "5_Abusive_Wife":    ("abusive_wife", "neutral", ""),
    "5_Alien":           ("alien", "neutral", ""),
    "5_Animal":          ("animal", "neutral", ""),
    "5_Arthoe":          ("arthoe", "smug", ""),
    "5_Ashbie_and_Enbie_Girl": ("ashbie", "neutral", "girl"),
    "5_Blackjak":        ("blackjak", "neutral", ""),
    "5_Blobjak":         ("blobjak", "neutral", ""),
    "5_Bruce":           ("bruce", "neutral", ""),
    "5_Coomer":          ("coomer", "sad", ""),
    "5_Craig":           ("craig", "neutral", ""),
    "5_Daddys_Girl":     ("daddys_girl", "neutral", "girl"),
    "5_E-Thot":          ("e_thot", "smug", ""),
    "5_Groomer":         ("groomer", "neutral", ""),
    "5_Hooker":          ("hooker", "smug", ""),
    "5_Objakt":          ("objakt", "neutral", ""),
    "5_Oomer":           ("oomer", "neutral", ""),
    "5_Pepe":            ("pepe", "neutral", ""),
    "5_Poljak":          ("poljak", "neutral", ""),
    "5_Shroomjak":       ("shroomjak", "shock", ""),
    "5_Stronkjak":       ("stronkjak", "angry", ""),
    "5_Tomboy":          ("tomboy", "neutral", ""),
    "5_Trad_Boywife":    ("trad_boywife", "neutral", ""),
    "5_Twinkjak":        ("twinkjak", "smile", ""),
    "5_Wojak_with_Background": ("wojak_bg", "neutral", "background"),
    "5_unsorted":        ("unsorted", "neutral", ""),
}

# 檔名關鍵字 → 表情（覆蓋分類的預設表情）
EMOTION_KEYWORDS = [
    ("cry", "cry"), ("tear", "cry"), ("sob", "cry"),
    ("angry", "angry"), ("rage", "angry"), ("mad", "angry"), ("scream", "angry"),
    ("smug", "smug"), ("smirk", "smug"),
    ("smile", "smile"), ("happy", "smile"), ("laugh", "smile"), ("feels_good", "smile"),
    ("sad", "sad"), ("tired", "sad"), ("depress", "sad"),
    ("shock", "shock"), ("surprise", "shock"), ("gasp", "shock"), ("soy", "shock"),
]


def safe_relative(rel: str) -> str:
    """只接受相對路徑，阻擋絕對路徑、磁碟代號、反斜線與 ..，避免寫出素材庫目錄。"""
    p = PurePosixPath(rel)
    if not rel or "\\" in rel or ":" in rel or p.is_absolute() or ".." in p.parts or not p.parts:
        raise ValueError(f"不合法的下載路徑：{rel}")
    return p.as_posix()


def download_file(url: str, dest: Path, expected_size: int) -> None:
    """串流下載到 .part，驗證大小後才原子替換；失敗不留半成品。"""
    tmp = dest.with_name(dest.name + ".part")
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as fh:
            shutil.copyfileobj(r, fh, 1024 * 1024)
        actual = tmp.stat().st_size
        if actual != expected_size:
            raise IOError(f"大小不符（下載 {actual} bytes，預期 {expected_size} bytes）")
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)


def list_folder(folder: str) -> list[dict]:
    """列出分類資料夾裡的圖檔（含子資料夾），依路徑排序。"""
    files, url = [], API + urllib.parse.quote(folder) + "?recursive=true"
    while url:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            files += json.load(r)
            link = r.headers.get("Link", "")
        url = None
        for part in link.split(","):  # 分頁
            if 'rel="next"' in part:
                url = part[part.find("<") + 1: part.find(">")]
    imgs = [f for f in files if f.get("type") == "file"
            and Path(f["path"]).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif")]
    return sorted(imgs, key=lambda f: f["path"])


def plan(limit: int | None = None, log=print) -> dict:
    """算出每個分類的總大小，回傳下載計畫。limit=None 表示不限總量（預設）。"""
    folders = {}
    for folder in APPROVED:
        folders[folder] = list_folder(folder)
        total = sum(f["size"] for f in folders[folder])
        log(f"{folder}: {len(folders[folder])} 張，{total / 1048576:.1f} MB")
    grand = sum(f["size"] for fs in folders.values() for f in fs)
    cap = "無上限" if limit is None else f"上限 {limit / 1048576:.0f} MB"
    log(f"全部：{sum(len(v) for v in folders.values())} 張，{grand / 1048576:.1f} MB（{cap}）")

    chosen: dict[str, list[dict]] = {}
    if limit is None or grand <= limit:
        chosen = folders
    else:
        # 有指定上限時才平均分配：小分類用不完的額度再分給其他分類
        remaining, budget_left = dict(folders), limit
        chosen = {k: [] for k in folders}
        while remaining:
            share = budget_left / len(remaining)
            small = {k: v for k, v in remaining.items() if sum(f["size"] for f in v) <= share}
            if not small:
                for k, v in remaining.items():
                    used = 0
                    for f in v:
                        if used + f["size"] > share:
                            break
                        chosen[k].append(f)
                        used += f["size"]
                break
            for k, v in small.items():
                chosen[k] = v
                budget_left -= sum(f["size"] for f in v)
                del remaining[k]
    total = sum(f["size"] for fs in chosen.values() for f in fs)
    log(f"計畫下載：{sum(len(v) for v in chosen.values())} 張，{total / 1048576:.1f} MB")
    return {"limit": limit, "total": total, "folders": {k: [{"path": f["path"], "size": f["size"]} for f in v]
                                                         for k, v in chosen.items()}}


def guess_emotion(path: str, default: str) -> str:
    name = Path(path).stem.lower()
    for kw, emo in EMOTION_KEYWORDS:
        if kw in name:
            return emo
    return default


def character_for_path(rel: str) -> tuple[str, str, str]:
    """素材庫相對路徑 → (角色, 表情, 標籤)。認得 hf、wojak-faces、wojak-parts 資料夾，其他歸到 unsorted。

    有沒有一開始的 "hf/" 都可以（HF API 回傳的路徑沒有這一段）。"""
    parts = PurePosixPath(rel).parts
    if parts and parts[0] == "hf":
        parts = parts[1:]
    if len(parts) >= 2:
        top = parts[0]
        if top == "wojak-faces":
            stem = PurePosixPath(rel).stem.lower()
            char = "pepe" if "pepe" in stem else "wojak"
            return char, guess_emotion(rel, "neutral"), "wojak-faces"
        if top == "wojak-parts":
            stem = PurePosixPath(rel).stem.lower()
            part_type = re.sub(r"\d+$", "", stem).lstrip("_")
            if part_type == "bg":
                return "wojak_bg", "neutral", "wojak-parts bg background"
            is_girl = "girl" in [p.lower() for p in parts[1:-1]]
            girl_tag = "girl " if is_girl else ""
            return "wojak_parts", "neutral", f"wojak-parts {girl_tag}{part_type}".strip()
        info = APPROVED.get(top)
        if info:
            character, emo, tag = info
            tags = f"{top.split('_', 1)[1].lower().replace('_', ' ')} {tag} hf".strip()
            return character, guess_emotion(rel, emo), tags
    return "unsorted", "neutral", ""


def download(the_plan: dict, root: Path = ROOT, log=print) -> dict:
    """依計畫下載並加入素材庫索引。已存在的檔案跳過。"""
    dest_root = root / "hf"
    done, skipped, failed, total = [], 0, [], 0
    with Library(root) as lib:
        for folder, files in the_plan["folders"].items():
            character, emo, tag = APPROVED[folder]
            for f in files:
                try:
                    rel = safe_relative(f["path"])
                except ValueError as e:
                    failed.append({"path": f["path"], "error": str(e)})
                    log(f"跳過不合法路徑：{f['path']}（{e}）")
                    continue
                dest = dest_root / rel
                if not (dest.exists() and dest.stat().st_size == f["size"]):
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    url = RESOLVE + urllib.parse.quote(rel)
                    try:
                        download_file(url, dest, f["size"])
                    except Exception as e:
                        failed.append({"path": rel, "error": str(e)})
                        log(f"失敗：{rel}（{e}）")
                        continue
                    time.sleep(0.05)
                else:
                    skipped += 1
                try:
                    tags = f"{folder.split('_', 1)[1].lower().replace('_', ' ')} {tag} hf".strip()
                    lib.add(dest, character, guess_emotion(rel, emo), tags, source="hf:" + REPO,
                            commit=False)   # 整個分類完成才 commit，減少磁碟 I/O
                except Exception as e:
                    failed.append({"path": rel, "error": f"索引失敗：{e}"})
                    continue
                done.append(rel)
                total += f["size"]
            lib.db.commit()
            log(f"{folder}: 完成 {len(files)} 張")
    result = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "downloaded": len(done), "bytes": total,
              "skipped_existing": skipped, "failed": failed, "files": done}
    (root / "download_log.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"完成：{len(done)} 張，{total / 1048576:.1f} MB，失敗 {len(failed)} 張")
    return result
