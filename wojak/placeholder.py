"""暫用角色圖與背景：用 Pillow 畫簡單的臉，等素材庫（D3～D4）接上後就不再需要。

角色圖是透明背景 PNG（RGBA），大小 600x700。
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

W, H = 600, 700
LINE = (30, 30, 30, 255)
SKIN = (250, 250, 248, 255)

# 各素材名稱的外型特徵（暫用）
STYLES = {
    "wojak":   {"hat": None, "jaw": False, "beard": False, "hair": None},
    "doomer":  {"hat": (25, 25, 25, 255), "jaw": False, "beard": True, "hair": None},
    "chad":    {"hat": None, "jaw": True, "beard": True, "hair": (230, 200, 90, 255)},
    "npc":     {"hat": None, "jaw": False, "beard": False, "hair": None, "skin": (200, 200, 200, 255)},
    "boomer":  {"hat": None, "jaw": False, "beard": False, "hair": (200, 200, 200, 255), "glasses": True},
    "zoomer":  {"hat": (220, 60, 60, 255), "jaw": False, "beard": False, "hair": None},
    "soyjak":  {"hat": None, "jaw": False, "beard": True, "hair": None, "glasses": True},
}


def _style(asset: str) -> dict:
    return STYLES.get(asset.lower(), STYLES["wojak"])


def draw_character(asset: str, emotion: str = "neutral") -> Image.Image:
    st = _style(asset)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    skin = st.get("skin", SKIN)

    # 身體（肩膀）
    d.rounded_rectangle((90, 560, 510, 760), radius=120, fill=(120, 130, 150, 255), outline=LINE, width=8)
    # 頭
    if st["jaw"]:
        d.polygon([(130, 200), (470, 200), (450, 470), (360, 570), (240, 570), (150, 470)],
                  fill=skin, outline=LINE)
        d.ellipse((130, 60, 470, 360), fill=skin)
        d.arc((130, 60, 470, 360), 180, 360, fill=LINE, width=8)
        d.line([(130, 210),(150, 470), (240, 570), (360, 570), (450, 470), (470, 210)], fill=LINE, width=8)
    else:
        d.ellipse((120, 60, 480, 580), fill=skin, outline=LINE, width=8)
    # 頭髮 / 帽子
    if st.get("hair"):
        d.chord((120, 40, 480, 300), 180, 360, fill=st["hair"], outline=LINE, width=6)
    if st["hat"]:
        d.chord((110, 30, 490, 330), 180, 360, fill=st["hat"], outline=LINE, width=6)
        d.rectangle((110, 170, 490, 200), fill=st["hat"], outline=LINE, width=6)
    # 鬍渣
    if st["beard"]:
        for x in range(200, 410, 18):
            for y in range(470, 545, 18):
                d.point((x + (y % 9), y), fill=(90, 90, 90, 255))
                d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(110, 110, 110, 255))

    # 眉毛、眼睛、嘴巴依表情
    ey = 300
    lx, rx = 230, 370
    brow = {
        "neutral": ((-35, -45, 35, -45), (-35, -45, 35, -45)),
        "smile":   ((-35, -50, 35, -55), (-35, -55, 35, -50)),
        "cry":     ((-35, -40, 35, -60), (-35, -60, 35, -40)),
        "sad":     ((-35, -40, 35, -58), (-35, -58, 35, -40)),
        "angry":   ((-35, -65, 35, -40), (-35, -40, 35, -65)),
        "smug":    ((-35, -50, 35, -50), (-35, -65, 35, -55)),
        "shock":   ((-35, -70, 35, -75), (-35, -75, 35, -70)),
    }[emotion]
    for cx, (x1, y1, x2, y2) in ((lx, brow[0]), (rx, brow[1])):
        d.line((cx + x1, ey + y1, cx + x2, ey + y2), fill=LINE, width=9)

    if emotion == "smug":
        for cx in (lx, rx):
            d.line((cx - 28, ey, cx + 28, ey), fill=LINE, width=8)
            d.arc((cx - 28, ey - 12, cx + 28, ey + 20), 0, 180, fill=LINE, width=6)
    elif emotion == "shock":
        for cx in (lx, rx):
            d.ellipse((cx - 28, ey - 28, cx + 28, ey + 28), fill=(255, 255, 255, 255), outline=LINE, width=7)
            d.ellipse((cx - 6, ey - 6, cx + 6, ey + 6), fill=LINE)
    else:
        for cx in (lx, rx):
            d.ellipse((cx - 22, ey - 14, cx + 22, ey + 14), fill=(255, 255, 255, 255), outline=LINE, width=6)
            d.ellipse((cx - 8, ey - 8, cx + 8, ey + 8), fill=LINE)
        if emotion == "cry":
            for cx in (lx, rx):
                d.rectangle((cx - 12, ey + 14, cx + 12, ey + 230), fill=(120, 180, 240, 200))

    if st.get("glasses"):
        for cx in (lx, rx):
            d.ellipse((cx - 45, ey - 38, cx + 45, ey + 38), outline=LINE, width=7)
        d.line((lx + 45, ey, rx - 45, ey), fill=LINE, width=7)

    # 鼻子
    d.line((300, 330, 285, 400, 310, 405), fill=LINE, width=6, joint="curve")
    # 嘴
    my = 470
    if emotion == "smile":
        d.arc((240, my - 50, 360, my + 30), 20, 160, fill=LINE, width=8)
    elif emotion in ("cry", "sad"):
        d.arc((245, my, 355, my + 70), 200, 340, fill=LINE, width=8)
    elif emotion == "angry":
        d.rectangle((250, my, 350, my + 30), fill=(255, 255, 255, 255), outline=LINE, width=7)
        d.line((250, my + 15, 350, my + 15), fill=LINE, width=4)
    elif emotion == "smug":
        d.line((250, my + 10, 340, my - 10), fill=LINE, width=8)
    elif emotion == "shock":
        d.ellipse((270, my - 15, 330, my + 55), fill=(60, 20, 20, 255), outline=LINE, width=7)
    else:
        d.line((255, my, 345, my), fill=LINE, width=8)
    return img


def character_image(asset: str, emotion: str, cache_dir: Path) -> Image.Image:
    """取得暫用角色圖（有快取就直接讀）。"""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{asset.lower()}_{emotion}.png"
    if path.exists():
        with Image.open(path) as img:
            return img.convert("RGBA")
    img = draw_character(asset, emotion)
    img.save(path)
    return img


BACKGROUNDS = {
    "default": ((60, 70, 90), (25, 28, 38)),
    "office":  ((205, 215, 225), (150, 160, 175)),
    "home":    ((235, 215, 185), (180, 150, 120)),
    "street":  ((150, 190, 230), (90, 95, 105)),
    "night":   ((20, 25, 60), (5, 5, 15)),
}


@lru_cache(maxsize=16)
def _background(name: str, size: tuple[int, int]) -> Image.Image:
    """畫一次就快取；回傳的是快取本體，呼叫端一律取 .copy()。"""
    w, h = size
    top, bottom = BACKGROUNDS.get(name, BACKGROUNDS["default"])
    img = Image.new("RGB", size)
    grad = Image.new("RGB", (1, h))
    gd = ImageDraw.Draw(grad)
    for y in range(h):
        t = y / (h - 1)
        gd.point((0, y), fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    img.paste(grad.resize((w, h), Image.NEAREST))
    d = ImageDraw.Draw(img)
    if name == "office":
        for x in range(160, w, 420):
            d.rectangle((x, 140, x + 260, 460), fill=(170, 210, 240), outline=(110, 120, 130), width=10)
        d.rectangle((0, int(h * 0.78), w, h), fill=(120, 110, 100))
    elif name == "home":
        d.rectangle((0, int(h * 0.75), w, h), fill=(150, 110, 80))
        d.rectangle((w - 520, 160, w - 200, 480), fill=(190, 225, 245), outline=(120, 90, 60), width=12)
    elif name == "street":
        d.rectangle((0, int(h * 0.72), w, h), fill=(70, 72, 78))
        for x in range(0, w, 240):
            d.rectangle((x + 40, int(h * 0.86), x + 160, int(h * 0.88)), fill=(230, 230, 230))
    elif name == "night":
        for i in range(60):
            x, y = (i * 397) % w, (i * 151) % int(h * 0.6)
            d.ellipse((x, y, x + 4, y + 4), fill=(240, 240, 200))
    return img


def draw_background(name: str | None, size: tuple[int, int]) -> Image.Image:
    """暫用背景：兩色漸層加上簡單的地面／窗戶。name 是圖檔路徑時直接讀圖。"""
    if name and Path(name).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and Path(name).exists():
        with Image.open(name) as img:
            return img.convert("RGB").resize(size, Image.LANCZOS)
    return _background((name or "default").lower(), size).copy()
