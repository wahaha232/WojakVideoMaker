"""算圖時找角色圖：素材庫優先，找不到才用暫用圖。

劇情裡 characters 的 asset 可以寫：
- 角色名稱（例如 doomer、chad）：從素材庫依「角色＋表情」找
- #編號（例如 #12）：固定用素材庫裡那一張（不管表情）
- 圖檔路徑：固定用那張圖；以 .png／.jpg 等結尾時一律當成路徑，檔案必須存在
  （例如寫 123.png 不會被當成素材庫的 #123）

依角色找圖的順序：角色的預設圖 → 同角色同表情 → 同角色 neutral → 同角色任何表情 → 關鍵字比對 → 暫用圖。
（劇情寫 #編號 或圖檔路徑時，一定優先用指定的那一張。）
同一個條件有多張時，依「角色代號＋表情」固定挑一張，同一支影片每次算出來都一樣。
"""
from __future__ import annotations

from . import paths

import hashlib
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from . import placeholder
from .library import ROOT, Asset, Library

BOX = (600, 700)  # 角色圖統一大小（和暫用圖一樣），角色底部對齊
CACHE_DIR = paths.CACHE_DIR / "placeholder"


@dataclass
class Resolved:
    source: str          # library / file / placeholder
    detail: str          # 素材檔名或說明
    exact: bool          # 是否找到指定的表情


def _pick(cands: list[Asset], seed: str) -> Asset:
    # 有透明背景的優先；多張時用 seed 固定挑選
    alpha = [a for a in cands if a.has_alpha] or cands
    h = int(hashlib.md5(seed.encode("utf-8")).hexdigest(), 16)
    return alpha[h % len(alpha)]


def find_asset(lib: Library | None, asset: str, emotion: str, seed: str = "") -> tuple[Asset | Path | None, bool]:
    """回傳（素材或檔案路徑或 None, 是否為指定表情）。"""
    a = asset.strip()
    if a.startswith("#") and a[1:].isdigit():
        got = lib.get(int(a[1:])) if lib else None
        return got, True
    p = Path(a)
    if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
        return (p if p.exists() else None), True
    if lib is None:
        return None, False
    name = a.lower()
    default = lib.character_default(name)
    if default is not None:
        return default, default.emotion == emotion
    seed = seed or name
    for emo, exact in ((emotion, True), ("neutral", False)):
        c = lib.query(character=name, emotion=emo, limit=500)
        if c:
            return _pick(c, f"{seed}:{emo}"), exact
    c = lib.query(character=name, limit=500)
    if c:
        return _pick(c, f"{seed}:any"), False
    c = lib.query(keyword=f"{name} {emotion}", limit=500) or lib.query(keyword=name, limit=500)
    if c:
        same = [x for x in c if x.emotion == emotion]
        return _pick(same or c, f"{seed}:kw"), bool(same)
    return None, False


def fit_to_box(img: Image.Image, box=BOX) -> Image.Image:
    """裁掉透明邊，等比縮放放進 box，水平置中、底部對齊。"""
    img = img.convert("RGBA")
    bbox = img.getchannel("A").getbbox()
    if bbox:
        img = img.crop(bbox)
    scale = min(box[0] / img.width, box[1] / img.height)
    img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
    out = Image.new("RGBA", box, (0, 0, 0, 0))
    out.alpha_composite(img, ((box[0] - img.width) // 2, box[1] - img.height))
    return out


class AssetResolver:
    CACHE_SIZE = 256

    def __init__(self, root: Path = ROOT, use_library: bool = True):
        self.lib = Library(root) if use_library and (root / "library.db").exists() else None
        self.report: dict[tuple[str, str], Resolved] = {}
        # 每個 resolver 自己的快取；不要用類別層級的 @lru_cache（會把 self 留在類別層級，
        # 舊的 resolver 與圖片無法回收）。
        self._cache: dict[tuple[str, str, str], Image.Image] = {}

    def close(self):
        if self.lib:
            self.lib.close()

    def _remember(self, key: tuple[str, str, str], img: Image.Image) -> Image.Image:
        if len(self._cache) >= self.CACHE_SIZE:
            self._cache.pop(next(iter(self._cache)))
        self._cache[key] = img
        return img

    def character_image(self, asset: str, emotion: str, seed: str = "") -> Image.Image:
        key = (asset, emotion, seed)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        found, exact = find_asset(self.lib, asset, emotion, seed)
        if isinstance(found, Asset):
            with Image.open(found.path(self.lib.root)) as img:
                out = fit_to_box(img)
            self.report[(asset, emotion)] = Resolved("library", f"#{found.id} {found.file}", exact)
            return self._remember(key, out)
        if isinstance(found, Path):
            with Image.open(found) as img:
                out = fit_to_box(img)
            self.report[(asset, emotion)] = Resolved("file", str(found), True)
            return self._remember(key, out)
        self.report[(asset, emotion)] = Resolved("placeholder", "素材庫找不到，用暫用圖", False)
        return self._remember(key, placeholder.character_image(asset, emotion, CACHE_DIR))
