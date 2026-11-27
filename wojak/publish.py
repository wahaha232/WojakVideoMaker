"""上傳用資料：縮圖（1280x720 JPG）、標題、說明、標籤文字（手動上傳 YouTube 用）。"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from . import compose, placeholder
from .script import Script


def _main_characters(script: Script) -> list[tuple[str, str]]:
    """台詞最多的兩個角色，各取他最常用的表情。"""
    count: dict[str, int] = {}
    emos: dict[str, dict[str, int]] = {}
    for s in script.scenes:
        for ln in s.lines:
            count[ln.who] = count.get(ln.who, 0) + 1
            emos.setdefault(ln.who, {})
            emos[ln.who][ln.emotion] = emos[ln.who].get(ln.emotion, 0) + 1
    top = sorted(count, key=lambda k: -count[k])[:2]
    # 先比使用次數，同次數才偏好非 neutral（不要讓只出現 1 次的 angry 蓋掉 20 次 neutral）
    return [(k, max(emos[k], key=lambda e: (emos[k][e], e != "neutral"))) for k in top]


def make_thumbnail(script: Script, path: Path, resolver=None) -> Path:
    size = (1280, 720)
    bg_name = next((s.background for s in script.scenes if s.type == "dialog" and s.background), "default")
    img = placeholder.draw_background(bg_name, size).convert("RGBA")
    img = Image.alpha_composite(img, Image.new("RGBA", size, (0, 0, 0, 90)))
    resolver = resolver or compose.get_resolver()
    chars = _main_characters(script)
    slots = [(330, 1.0), (950, 1.0)] if len(chars) == 2 else [(640, 1.05)]
    for (who, emo), (cx, scale) in zip(chars, slots):
        art = resolver.character_image(script.characters[who].asset, emo, who)
        w, h = int(art.width * 0.85 * scale), int(art.height * 0.85 * scale)
        art = art.resize((w, h), Image.LANCZOS)
        img.alpha_composite(art, (cx - w // 2, size[1] - h + 30))
    # 標題：上方大字，黃字黑框
    d = ImageDraw.Draw(img)
    fnt = compose.font(96)
    lines = compose.wrap_text(script.title, fnt, 1180)[:2]
    asc, desc = fnt.getmetrics()
    for i, ln in enumerate(lines):
        x = (size[0] - fnt.getlength(ln)) / 2
        d.text((x, 30 + i * (asc + desc + 6)), ln, font=fnt, fill=(255, 230, 40), stroke_width=8, stroke_fill=(0, 0, 0))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(path, quality=92)
    return path


def upload_text(script: Script) -> dict[str, str]:
    names = [c.name for c in script.characters.values()]
    first_lines = [ln.text for s in script.scenes for ln in s.lines][:2]
    desc = "\n".join([
        f"{script.title}",
        "",
        "「" + "」「".join(first_lines) + "」" if first_lines else "",
        "",
        f"登場角色：{'、'.join(names)}",
        "",
        "#wojak #迷因 #搞笑",
    ])
    tags = ["wojak", "迷因", "meme", "搞笑", "短劇", script.title] + names
    seen, uniq = set(), []
    for t in tags:
        if t and t not in seen:
            seen.add(t)
            uniq.append(t)
    return {"title": script.title[:100], "description": desc, "tags": ", ".join(uniq)}


def write_upload_info(script: Script, out_dir: Path, resolver=None) -> tuple[Path, Path]:
    thumb = make_thumbnail(script, out_dir / "thumbnail.jpg", resolver)
    info = upload_text(script)
    txt = out_dir / "upload_info.txt"
    txt.write_text(f"【標題】\n{info['title']}\n\n【說明】\n{info['description']}\n\n【標籤】\n{info['tags']}\n",
                   encoding="utf-8")
    return thumb, txt
