"""手動匯入用的去背（rembg）。

第一次使用時 rembg 會下載模型到使用者資料夾的 .rembg/models（u2net 約 176 MB）。
Wojak 圖多半是白底線稿，先試「白底轉透明」這種快速方法，效果不好再用 rembg。
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

MODEL = "u2net"
_session = None


def has_transparency(img: Image.Image) -> bool:
    if img.mode not in ("RGBA", "LA", "P"):
        return False
    return img.convert("RGBA").getchannel("A").getextrema()[0] < 250


def remove_white_background(img: Image.Image, threshold: int = 245) -> Image.Image:
    """從四邊開始把相連的白色區域變透明（不會把臉內部的白色挖掉）。"""
    rgb = img.convert("RGB")
    w, h = rgb.size
    # 用 floodfill 從四角與邊緣標記背景
    marker = rgb.copy()
    key = (255, 0, 255)
    from PIL import ImageDraw
    gray = rgb.convert("L")
    mask_white = gray.point(lambda v: 255 if v >= threshold else 0)
    seeds = [(x, 0) for x in range(0, w, max(1, w // 40))] + [(x, h - 1) for x in range(0, w, max(1, w // 40))] + \
            [(0, y) for y in range(0, h, max(1, h // 40))] + [(w - 1, y) for y in range(0, h, max(1, h // 40))]
    for s in seeds:
        if mask_white.getpixel(s) == 255 and marker.getpixel(s) != key:
            ImageDraw.floodfill(marker, s, key, thresh=255 - threshold + 10)
    diff = ImageChops.difference(marker, Image.new("RGB", (w, h), key)).convert("L")
    alpha = diff.point(lambda v: 0 if v == 0 else 255).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    out = img.convert("RGBA")
    out.putalpha(alpha)
    return out


def remove_background_ai(img: Image.Image) -> Image.Image:
    global _session
    from rembg import new_session, remove
    if _session is None:
        _session = new_session(MODEL)
    return remove(img.convert("RGBA"), session=_session)


def cutout(src: str | Path, dest: str | Path, method: str = "auto") -> str:
    """去背後存成 PNG，回傳實際使用的方法：keep / white / ai。
    auto：原本就透明就不動；白底比例高就用白底轉透明；否則用 rembg。"""
    img = Image.open(src)
    img.load()
    dest = Path(dest)
    if method == "auto":
        if has_transparency(img):
            method = "keep"
        else:
            g = img.convert("L")
            w, h = g.size
            border = [g.getpixel((x, y)) for x in range(0, w, max(1, w // 50)) for y in (0, h - 1)] + \
                     [g.getpixel((x, y)) for y in range(0, h, max(1, h // 50)) for x in (0, w - 1)]
            method = "white" if sum(v >= 240 for v in border) / len(border) > 0.9 else "ai"
    if method == "keep":
        out = img.convert("RGBA")
    elif method == "white":
        out = remove_white_background(img)
    elif method == "ai":
        out = remove_background_ai(img)
    else:
        raise ValueError(f"不認識的去背方法：{method}")
    out.save(dest.with_suffix(".png"))
    return method
