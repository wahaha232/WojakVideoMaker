"""素材庫：SQLite 索引（檔名、角色、表情、標籤、縮圖）。

素材圖放在 assets/library/（不進 git），索引是 assets/library/library.db，
縮圖在 assets/library/thumbs/。file 欄位存相對於素材庫根目錄的路徑。
"""
from __future__ import annotations

from . import paths

import hashlib
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image

ROOT = paths.LIBRARY_DIR
THUMB_SIZE = 256
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS assets (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    file      TEXT NOT NULL UNIQUE,
    character TEXT NOT NULL,
    emotion   TEXT NOT NULL DEFAULT 'neutral',
    tags      TEXT NOT NULL DEFAULT '',
    source    TEXT NOT NULL DEFAULT 'manual',
    width     INTEGER,
    height    INTEGER,
    has_alpha INTEGER NOT NULL DEFAULT 0,
    thumb     TEXT,
    added_at  TEXT NOT NULL,
    hidden    INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_assets_character ON assets(character, emotion);
CREATE TABLE IF NOT EXISTS character_defaults (
    character TEXT PRIMARY KEY,
    asset_id  INTEGER NOT NULL
);
"""


@dataclass
class Asset:
    id: int
    file: str
    character: str
    emotion: str
    tags: str
    source: str
    width: int
    height: int
    has_alpha: bool
    thumb: str | None
    hidden: bool = False

    def path(self, root: Path = ROOT) -> Path:
        return root / self.file


class Library:
    def __init__(self, root: str | Path = ROOT):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "thumbs").mkdir(exist_ok=True)
        self.db = sqlite3.connect(self.root / "library.db")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        cols = {r[1] for r in self.db.execute("PRAGMA table_info(assets)")}
        if "hidden" not in cols:  # 舊版資料庫升級
            self.db.execute("ALTER TABLE assets ADD COLUMN hidden INTEGER NOT NULL DEFAULT 0")
            self.db.commit()

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    # ---- 新增 ----
    def _make_thumb(self, src: Path, rel: str) -> tuple[str, int, int, bool]:
        with Image.open(src) as im:
            im.load()
            w, h = im.size
            has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
            if has_alpha:  # 真的有透明像素才算
                a = im.convert("RGBA").getchannel("A")
                has_alpha = a.getextrema()[0] < 250
            th = im.convert("RGBA")
            th.thumbnail((THUMB_SIZE, THUMB_SIZE))
        name = hashlib.sha1(rel.encode("utf-8")).hexdigest()[:16] + ".png"
        th.save(self.root / "thumbs" / name)
        return f"thumbs/{name}", w, h, bool(has_alpha)

    def add(self, file: str | Path, character: str, emotion: str = "neutral",
            tags: str | list[str] = "", source: str = "manual", copy_into: str | None = None,
            commit: bool = True) -> int:
        """把圖加進索引。file 在素材庫外面時，會複製到 <root>/<copy_into 或 manual>/。回傳 id。
        commit=False 供批次匯入使用；呼叫端要自己 commit()。"""
        src = Path(file).resolve()
        if not src.exists():
            raise FileNotFoundError(src)
        if src.suffix.lower() not in IMAGE_EXTS:
            raise ValueError(f"不支援的圖檔格式：{src.suffix}")
        try:
            rel = src.relative_to(self.root.resolve()).as_posix()
        except ValueError:
            dest_dir = self.root / (copy_into or "manual")
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / src.name
            n = 1
            while dest.exists():
                dest = dest_dir / f"{src.stem}_{n}{src.suffix}"
                n += 1
            shutil.copy2(src, dest)
            src = dest.resolve()
            rel = src.relative_to(self.root.resolve()).as_posix()
        thumb, w, h, alpha = self._make_thumb(src, rel)
        if isinstance(tags, list):
            tags = " ".join(tags)
        # RETURNING id 在 ON CONFLICT DO UPDATE 時也可靠（SQLite 3.35+，Python 3.10 內建 3.37）。
        row = self.db.execute(
            """INSERT INTO assets(file, character, emotion, tags, source, width, height, has_alpha, thumb, added_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(file) DO UPDATE SET character=excluded.character, emotion=excluded.emotion,
                 tags=excluded.tags, source=excluded.source, width=excluded.width, height=excluded.height,
                 has_alpha=excluded.has_alpha, thumb=excluded.thumb
               RETURNING id""",
            (rel, character.lower(), emotion.lower(), tags.lower().strip(), source, w, h, int(alpha), thumb,
             datetime.now().isoformat(timespec="seconds"))).fetchone()
        if commit:
            self.db.commit()
        return row[0]

    def import_image(self, file: str | Path, character: str, emotion: str = "neutral",
                     tags: str | list[str] = "", cutout_method: str = "auto") -> tuple[int, str]:
        """手動匯入：去背後存到 <root>/manual/，加入索引。回傳（id, 去背方法）。"""
        from .cutout import cutout
        src = Path(file)
        dest_dir = self.root / "manual"
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / (src.stem + ".png")
        n = 1
        while dest.exists():
            dest = dest_dir / f"{src.stem}_{n}.png"
            n += 1
        method = cutout(src, dest, cutout_method)
        return self.add(dest, character, emotion, tags, source=f"manual:{method}"), method

    def remove(self, asset_id: int, delete_file: bool = False) -> None:
        row = self.db.execute("SELECT file, thumb FROM assets WHERE id=?", (asset_id,)).fetchone()
        if not row:
            return
        self.db.execute("DELETE FROM character_defaults WHERE asset_id=?", (asset_id,))
        self.db.execute("DELETE FROM assets WHERE id=?", (asset_id,))
        self.db.commit()
        if row["thumb"]:
            (self.root / row["thumb"]).unlink(missing_ok=True)
        if delete_file:
            (self.root / row["file"]).unlink(missing_ok=True)

    def set_hidden(self, asset_id: int, hidden: bool) -> None:
        self.db.execute("UPDATE assets SET hidden=? WHERE id=?", (int(hidden), asset_id))
        self.db.commit()

    def set_character_default(self, character: str, asset_id: int) -> None:
        """把某張素材設為角色的預設圖（素材庫升級會自動建立資料表）。"""
        self.db.execute("""INSERT INTO character_defaults(character, asset_id) VALUES(?,?)
                           ON CONFLICT(character) DO UPDATE SET asset_id=excluded.asset_id""",
                        (character.lower().strip(), asset_id))
        self.db.commit()

    def clear_character_default(self, character: str) -> None:
        self.db.execute("DELETE FROM character_defaults WHERE character=?", (character.lower().strip(),))
        self.db.commit()

    def character_default(self, character: str) -> Asset | None:
        """回傳角色的預設圖；素材不存在或已隱藏時回傳 None。"""
        r = self.db.execute("""SELECT a.* FROM character_defaults d JOIN assets a ON a.id=d.asset_id
                               WHERE d.character=? AND a.hidden=0""",
                            (character.lower().strip(),)).fetchone()
        return self._row(r) if r else None

    def set_tags(self, asset_id: int, character: str | None = None, emotion: str | None = None,
                 tags: str | None = None) -> None:
        updates = {col: val.lower().strip()
                   for col, val in (("character", character), ("emotion", emotion), ("tags", tags))
                   if val is not None}
        if not updates:
            return
        sql = "UPDATE assets SET " + ", ".join(f"{col}=?" for col in updates) + " WHERE id=?"
        self.db.execute(sql, (*updates.values(), asset_id))
        self.db.commit()

    # ---- 查詢 ----
    @staticmethod
    def _row(r) -> Asset:
        return Asset(r["id"], r["file"], r["character"], r["emotion"], r["tags"], r["source"],
                     r["width"], r["height"], bool(r["has_alpha"]), r["thumb"], bool(r["hidden"]))

    def get(self, asset_id: int) -> Asset | None:
        r = self.db.execute("SELECT * FROM assets WHERE id=?", (asset_id,)).fetchone()
        return self._row(r) if r else None

    def query(self, character: str | None = None, emotion: str | None = None,
              keyword: str | None = None, limit: int = 200, include_hidden: bool = False) -> list[Asset]:
        """依角色、表情、關鍵字（比對檔名、角色、標籤）查詢。關鍵字可用空白分隔多個，全部都要符合。
        隱藏的素材預設不列出（算圖自動挑圖時也不會用到）。"""
        sql, args = "SELECT * FROM assets WHERE 1=1", []
        if not include_hidden:
            sql += " AND hidden=0"
        if character:
            sql += " AND character=?"
            args.append(character.lower())
        if emotion:
            sql += " AND emotion=?"
            args.append(emotion.lower())
        for kw in (keyword or "").lower().split():
            sql += " AND (file LIKE ? OR character LIKE ? OR tags LIKE ? OR emotion LIKE ?)"
            args += [f"%{kw}%"] * 4
        sql += " ORDER BY has_alpha DESC, id LIMIT ?"
        args.append(limit)
        return [self._row(r) for r in self.db.execute(sql, args)]

    def sync_missing(self, infer=None, progress=None) -> int:
        """把素材庫資料夾裡「有檔案、索引沒有」的圖補進資料庫，回傳新增張數。

        infer(rel_path) 回傳 (角色, 表情, 標籤)；沒給就歸到 unsorted。
        progress(已處理, 總數) 可選，讓 GUI 顯示進度。"""
        known = {r[0] for r in self.db.execute("SELECT file FROM assets")}
        pending = []
        for p in self.root.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in IMAGE_EXTS:
                continue
            rel = p.relative_to(self.root).as_posix()
            if rel.startswith("thumbs/") or rel in known:
                continue
            pending.append((p, rel))
        added = 0
        for p, rel in pending:
            character, emotion, tags = infer(rel) if infer else ("unsorted", "neutral", "")
            try:
                self.add(p, character, emotion, tags, source="scan", commit=False)
                added += 1
            except Exception:
                continue
            if added % 200 == 0:
                self.db.commit()
            if progress:
                progress(added, len(pending))
        self.db.commit()
        return added

    def stats(self) -> list[tuple[str, str, int]]:
        return [tuple(r) for r in self.db.execute(
            "SELECT character, emotion, COUNT(*) FROM assets GROUP BY character, emotion ORDER BY character, emotion")]

    def count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM assets").fetchone()[0]

    def list_characters(self, include_hidden: bool = False, order_by_count: bool = False) -> list[str]:
        """角色代號清單；GUI 不用再直接碰 lib.db。"""
        sql = "SELECT character FROM assets"
        if not include_hidden:
            sql += " WHERE hidden=0"
        sql += " GROUP BY character ORDER BY " + ("COUNT(*) DESC, character" if order_by_count else "character")
        return [r[0] for r in self.db.execute(sql)]
