r"""把專案的全部程式碼整理成一份 TXT（UTF-8 BOM、CRLF），方便閱讀或交給其他 AI 審查。

用法：.venv\Scripts\python tools\export_code_txt.py [-o 輸出檔]
預設輸出到專案根目錄的 WojakVideoMaker_全部程式碼.txt。
"""
from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "WojakVideoMaker_全部程式碼.txt"

CORE = ["wojak/__init__.py", "wojak/paths.py", "wojak/script.py", "wojak/prompt.py",
        "wojak/assets.py", "wojak/placeholder.py", "wojak/library.py", "wojak/dataset.py",
        "wojak/cutout.py", "wojak/compose.py", "wojak/tts.py", "wojak/render.py",
        "wojak/publish.py", "wojak/proc.py", "wojak/__main__.py"]
GUI = ["wojak/gui/__init__.py", "wojak/gui/__main__.py", "wojak/gui/main_window.py",
       "wojak/gui/script_page.py", "wojak/gui/characters_page.py", "wojak/gui/library_page.py",
       "wojak/gui/preview_page.py", "wojak/gui/output_page.py"]
TOOLS = ["tools/build_exe.ps1", "tools/gui_smoke.py", "tools/gui_flow_test.py",
         "tools/gui_close_test.py", "tools/export_code_txt.py"]
TESTS = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").glob("*.py"))
SETUP = ["wojak_app.py", "WojakVideoMaker.spec", "requirements.txt", ".gitignore"]

GROUPS = [("入口與設定", SETUP), ("wojak 核心", CORE), ("wojak 介面", GUI),
          ("工具與建置", TOOLS), ("測試", TESTS)]


def read_text(path: Path) -> str:
    data = path.read_bytes()
    for enc in ("utf-8-sig", "cp950"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def build(out: Path) -> tuple[int, int, int]:
    files = [(group, rel) for group, rels in GROUPS for rel in rels]
    missing = [rel for _g, rel in files if not (ROOT / rel).exists()]
    if missing:
        raise FileNotFoundError(f"缺少檔案：{missing}")

    entries = []
    total_lines = total_bytes = 0
    for group, rel in files:
        path = ROOT / rel
        text = read_text(path).replace("\r\n", "\n").replace("\r", "\n")
        n = len(text.splitlines())
        total_lines += n
        total_bytes += path.stat().st_size
        entries.append((group, rel, n, text))

    lines = [
        "WOJAK 影片產生器 — 全部程式碼",
        f"產生時間：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"專案路徑：{ROOT}",
        "Python：3.12（.venv）；GUI：PySide6；輸出：Pillow＋FFmpeg",
        "",
        f"共 {len(entries)} 個檔案、{total_lines:,} 行、{total_bytes / 1024:.1f} KB（原始位元組）",
        "不含：.venv、assets（素材庫／快取）、dist、build、tmp、.git、範例 YAML、文件與報告。",
        "",
        "=" * 88,
        "【目錄】",
        "=" * 88,
    ]
    current = None
    for group, rel, n, _text in entries:
        if group != current:
            current = group
            lines.append(f"[{group}]")
        lines.append(f"  {rel}（{n} 行）")
    lines.append("")

    for i, (group, rel, n, text) in enumerate(entries, 1):
        lines += [
            "=" * 88,
            f"檔案 {i}/{len(entries)}：{rel}",
            f"分類：{group}　行數：{n}",
            "=" * 88,
        ]
        lines.extend(text.splitlines())
        lines.append("")

    out.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8-sig"))
    return len(entries), total_lines, total_bytes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="輸出全部程式碼 TXT")
    ap.add_argument("-o", "--out", default=str(DEFAULT_OUT))
    args = ap.parse_args(argv)
    out = Path(args.out)
    n, lines, size = build(out)
    print(f"已寫入 {out}")
    print(f"檔案 {n}、行數 {lines:,}、原始位元組 {size / 1024:.1f} KB、TXT {out.stat().st_size / 1024:.1f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
