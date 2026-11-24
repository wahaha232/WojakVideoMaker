"""命令列入口：python -m wojak <指令> 劇情.yaml"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .script import ScriptError, load_script


def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog="python -m wojak", description="WOJAK 影片產生器")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_check = sub.add_parser("check", help="只檢查劇情格式")
    p_check.add_argument("script")
    p_frames = sub.add_parser("frames", help="輸出每個場景的 PNG")
    p_frames.add_argument("script")
    p_frames.add_argument("-o", "--out", help="輸出資料夾（預設 output/<劇情檔名>/frames）")
    p_render = sub.add_parser("render", help="算出 MP4（含配音、字幕）")
    p_render.add_argument("script")
    p_render.add_argument("-o", "--out", help="輸出資料夾（預設 output/<劇情檔名>）")
    args = ap.parse_args(argv)

    try:
        script = load_script(args.script)
    except ScriptError as e:
        print(e, file=sys.stderr)
        return 2
    except OSError as e:
        print(f"讀不到劇情檔：{e}", file=sys.stderr)
        return 2

    n_lines = sum(len(s.lines) for s in script.scenes)
    print(f"劇情「{script.title}」：{len(script.characters)} 個角色、{len(script.scenes)} 個場景、{n_lines} 句台詞")
    if args.cmd == "check":
        print("格式正確")
        return 0

    if args.cmd == "render":
        from .render import render_video
        out = Path(args.out) if args.out else Path("output") / Path(args.script).stem
        try:
            render_video(script, out)
        except RuntimeError as e:
            print(e, file=sys.stderr)
            return 1
        return 0

    from .compose import render_scenes
    out = Path(args.out) if args.out else Path("output") / Path(args.script).stem / "frames"
    paths = render_scenes(script, out)
    print(f"已輸出 {len(paths)} 張畫面到 {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
