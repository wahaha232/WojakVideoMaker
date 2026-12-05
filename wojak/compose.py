"""場景畫面合成（1920x1080）。

- card：一張字卡畫面
- dialog：每一句台詞一張畫面（說話的角色放大、頭上出現對話框）
"""
from __future__ import annotations

from . import paths

import os
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import placeholder
from .script import Scene, Script

SIZE = (1920, 1080)
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msjhbd.ttc",
    r"C:\Windows\Fonts\msjh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    r"C:\Windows\Fonts\NotoSansTC-VF.ttf",
    r"C:\Windows\Fonts\NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
]
NO_LINE_START = set("，。！？、；：」』）】…—,.!?;:)]")
CACHE_DIR = paths.CACHE_DIR / "placeholder"


@lru_cache(maxsize=32)
def font(size: int) -> ImageFont.FreeTypeFont:
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    raise FileNotFoundError("找不到中文字型，已嘗試：\n" + "\n".join(FONT_CANDIDATES))


def wrap_text(text: str, fnt: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    """逐字換行（中文沒有空白可以斷）；英文單字盡量不切開。"""
    lines: list[str] = []
    for para in text.split("\n"):
        cur = ""
        tokens: list[str] = []
        buf = ""
        for ch in para:  # 把連續英數字合成一個單字
            if ch.isascii() and (ch.isalnum() or ch in "'-"):
                buf += ch
            else:
                if buf:
                    tokens.append(buf)
                    buf = ""
                tokens.append(ch)
        if buf:
            tokens.append(buf)
        for tok in tokens:
            # 行首禁則：結尾標點不放到下一行開頭，寧可讓這行稍微超出
            if fnt.getlength(cur + tok) <= max_width or not cur or tok in NO_LINE_START:
                cur += tok
            else:
                lines.append(cur.rstrip())
                cur = tok.lstrip()
        lines.append(cur)
    return lines


def _draw_text_block(d: ImageDraw.ImageDraw, lines: list[str], fnt, center_x: int, top: int,
                     fill, line_gap: int = 12, stroke: int = 0, stroke_fill=None) -> int:
    asc, desc = fnt.getmetrics()
    lh = asc + desc + line_gap
    for i, ln in enumerate(lines):
        w = fnt.getlength(ln)
        d.text((center_x - w / 2, top + i * lh), ln, font=fnt, fill=fill,
               stroke_width=stroke, stroke_fill=stroke_fill)
    return lh * len(lines) - line_gap


def render_card(scene: Scene, size=SIZE) -> Image.Image:
    img = placeholder.draw_background(scene.background or "night", size).convert("RGBA")
    shade = Image.new("RGBA", size, (0, 0, 0, 110))
    img = Image.alpha_composite(img, shade)
    d = ImageDraw.Draw(img)
    w, h = size
    main_f = font(110)
    sub_f = font(56)
    main_lines = wrap_text(scene.text, main_f, int(w * 0.8))
    sub_lines = wrap_text(scene.subtext, sub_f, int(w * 0.8)) if scene.subtext else []
    asc, desc = main_f.getmetrics()
    main_h = (asc + desc + 12) * len(main_lines) - 12
    sasc, sdesc = sub_f.getmetrics()
    sub_h = ((sasc + sdesc + 12) * len(sub_lines) - 12 + 50) if sub_lines else 0
    top = (h - main_h - sub_h) // 2
    _draw_text_block(d, main_lines, main_f, w // 2, top, (255, 255, 255), stroke=4, stroke_fill=(0, 0, 0))
    if sub_lines:
        _draw_text_block(d, sub_lines, sub_f, w // 2, top + main_h + 50, (230, 230, 120))
    return img.convert("RGB")


def _speakers(scene: Scene) -> list[str]:
    seen: list[str] = []
    for ln in scene.lines:
        if ln.who not in seen:
            seen.append(ln.who)
    return seen


def _slot_centers(n: int, width: int) -> list[int]:
    if n == 1:
        return [width // 2]
    if n == 2:
        return [int(width * 0.27), int(width * 0.73)]
    return [int(width * (i + 1) / (n + 1)) for i in range(n)]


def _draw_bubble(img: Image.Image, text: str, name: str, anchor_x: int, anchor_y: int) -> None:
    """在 anchor（角色頭頂）上方畫對話框，框會限制在畫面內。"""
    w, h = img.size
    d = ImageDraw.Draw(img)
    fnt = font(58)
    name_f = font(40)
    max_w = 860
    lines = wrap_text(text, fnt, max_w)
    asc, desc = fnt.getmetrics()
    lh = asc + desc + 12
    text_w = max(fnt.getlength(ln) for ln in lines)
    pad_x, pad_y = 50, 36
    bw = int(max(text_w, name_f.getlength(name) + 20) + pad_x * 2)
    bh = int(lh * len(lines) - 12 + pad_y * 2 + 56)
    bx = min(max(anchor_x - bw // 2, 30), w - bw - 30)
    by = max(anchor_y - bh - 60, 30)
    # 尾巴
    tail_x = min(max(anchor_x, bx + 60), bx + bw - 60)
    d.polygon([(tail_x - 35, by + bh - 4), (tail_x + 35, by + bh - 4), (anchor_x, min(anchor_y, by + bh + 55))],
              fill=(255, 255, 255), outline=(20, 20, 20))
    d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=36, fill=(255, 255, 255), outline=(20, 20, 20), width=6)
    # 蓋掉尾巴和框的接縫
    d.line((tail_x - 31, by + bh - 3, tail_x + 31, by + bh - 3), fill=(255, 255, 255), width=8)
    d.text((bx + pad_x, by + pad_y - 8), name, font=name_f, fill=(200, 60, 40))
    for i, ln in enumerate(lines):
        d.text((bx + pad_x, by + pad_y + 50 + i * lh), ln, font=fnt, fill=(20, 20, 20))


_default_resolver = None


def draw_mouth(img: Image.Image, cx: float, cy: float, width: float, openness: float) -> None:
    """在角色臉上畫嘴巴。width 是嘴巴寬度（像素），openness 0（閉）～1（大張）。"""
    d = ImageDraw.Draw(img)
    w = max(8.0, width)
    h = max(w * 0.10, w * 0.62 * min(1.0, max(0.0, openness)))
    line = max(2, int(round(w * 0.07)))
    box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    d.ellipse(box, fill=(88, 28, 32, 255), outline=(24, 24, 28, 255), width=line)
    if openness >= 0.5:
        inner_h = h * 0.30
        d.rectangle((box[0] + line, box[1] + line, box[2] - line, box[1] + inner_h),
                    fill=(248, 248, 246, 255))



def get_resolver():
    global _default_resolver
    if _default_resolver is None:
        from .assets import AssetResolver
        _default_resolver = AssetResolver()
    return _default_resolver


def render_dialog_line(script: Script, scene: Scene, line_index: int, size=SIZE, resolver=None,
                       mouth: float | None = None) -> Image.Image:
    """dialog 場景的第 line_index 句畫面。每個角色顯示自己最近一次說話時的表情。

    mouth：說話角色的張嘴幅度 0～1；None 表示不畫嘴巴動畫（角色設定沒開 mouth 時）。"""
    w, h = size
    img = placeholder.draw_background(scene.background, size).convert("RGBA")
    speakers = _speakers(scene)
    centers = _slot_centers(len(speakers), w)
    current = scene.lines[line_index]

    # 每個角色目前的表情：到這一句為止最後一次說話的表情
    emotions = {s: "neutral" for s in speakers}
    for ln in scene.lines[: line_index + 1]:
        emotions[ln.who] = ln.emotion

    resolver = resolver or get_resolver()
    bubble_anchor = None
    mouth_box = None
    for who, cx in zip(speakers, centers):
        ch = script.characters[who]
        art = resolver.character_image(ch.asset, emotions[who], who)
        talking = who == current.who
        scale = 0.95 if talking else 0.78
        if len(speakers) >= 3:
            scale *= 0.8
        aw, ah = int(art.width * scale), int(art.height * scale)
        art = art.resize((aw, ah), Image.LANCZOS)
        if not talking:  # 沒說話的角色稍微變暗
            dim = Image.new("RGBA", art.size, (0, 0, 0, 0))
            dim.putalpha(art.getchannel("A").point(lambda a: a * 70 // 255))
            art = Image.alpha_composite(art, dim)
        x, y = cx - aw // 2, h - ah + 40
        img.alpha_composite(art, (x, y))
        if talking:
            bubble_anchor = (cx, y + 40)
            mouth_box = (x, y, aw, ah)

    if mouth is not None and mouth_box is not None:
        ch = script.characters[current.who]
        if ch.mouth is not None:
            bx, by, bw, bh = mouth_box
            draw_mouth(img, bx + bw * ch.mouth[0] / 100.0, by + bh * ch.mouth[1] / 100.0,
                       bw * 0.15, mouth)

    if bubble_anchor:
        _draw_bubble(img, current.text, script.characters[current.who].name, *bubble_anchor)
    return img.convert("RGB")


def render_scenes(script: Script, out_dir: str | Path) -> list[Path]:
    """把每個場景（dialog 是每一句）輸出成 PNG，回傳檔案路徑清單。"""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for i, scene in enumerate(script.scenes, 1):
        if scene.type == "card":
            p = out / f"scene{i:02d}.png"
            render_card(scene).save(p)
            paths.append(p)
        else:
            for j in range(len(scene.lines)):
                p = out / f"scene{i:02d}_line{j + 1:02d}.png"
                render_dialog_line(script, scene, j).save(p)
                paths.append(p)
    return paths
