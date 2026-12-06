"""命令列入口：python -m wojak <指令> 劇情.yaml"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .script import ScriptError, load_script


def _download_model() -> None:
    """下載／載入 rembg u2net 模型（第一次約 176 MB，之後直接使用快取）。"""
    from rembg import new_session
    print("準備 rembg u2net 模型（第一次約 176 MB）……")
    new_session("u2net")
    print("rembg 模型就緒")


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
    p_lib = sub.add_parser("library", help="素材庫：stats / search / add")
    lib_sub = p_lib.add_subparsers(dest="lib_cmd", required=True)
    lib_sub.add_parser("stats", help="各角色、表情的素材數量")
    p_search = lib_sub.add_parser("search", help="搜尋素材")
    p_search.add_argument("keyword", nargs="?", default="")
    p_search.add_argument("--character")
    p_search.add_argument("--emotion")
    p_search.add_argument("--limit", type=int, default=20)
    p_add = lib_sub.add_parser("add", help="手動匯入圖片")
    p_add.add_argument("files", nargs="+")
    p_add.add_argument("--character", required=True)
    p_add.add_argument("--emotion", default="neutral")
    p_add.add_argument("--tags", default="")
    p_add.add_argument("--cutout", default="auto", choices=["auto", "keep", "white", "ai"], help="去背方法")
    p_ds = sub.add_parser("dataset", help="HF 資料集（只限使用者同意的範圍）：plan / download")
    p_ds.add_argument("action", choices=["plan", "download"])
    p_ds.add_argument("--limit-mb", type=float, default=0, help="總量上限 MB；0=不限（預設）")
    p_model = sub.add_parser("model", help="rembg 去背模型：下載")
    p_model.add_argument("action", choices=["download"], nargs="?", default="download")
    p_setup = sub.add_parser("setup", help="下載同意範圍的素材庫與 rembg 模型")
    p_setup.add_argument("--limit-mb", type=float, default=0, help="素材總量上限 MB；0=不限（預設）")
    p_sfx = sub.add_parser("sfx", help="開源迷因／CC0 音效與語音包：download / list")
    p_sfx.add_argument("action", choices=["download", "list"], nargs="?", default="list")
    p_gen = sub.add_parser("generate", help="使用內建開源範本產生劇本 YAML")
    p_gen.add_argument("topic", help="影片主題")
    p_gen.add_argument("--theme", default="workplace", help="風格範本（workplace/investing/latenight/tech/fitness/daily）")
    p_gen.add_argument("--lines", type=int, default=9, help="台詞句數（預設 9，不設上限）")
    p_gen.add_argument("--no-mouth", action="store_true", help="關閉嘴巴動畫")
    p_gen.add_argument("-o", "--out", help="輸出 YAML 路徑（未填則印到標準輸出）")
    args = ap.parse_args(argv)

    def limit_bytes() -> int | None:
        return None if args.limit_mb <= 0 else int(args.limit_mb * 1048576)

    if args.cmd == "setup":
        from . import dataset
        ok = True
        try:
            p = dataset.plan(limit=limit_bytes())
            dataset.download(p)
        except Exception as e:
            print(f"素材下載失敗：{e}", file=sys.stderr)
            ok = False
        try:
            _download_model()
        except Exception as e:
            print(f"模型下載失敗：{e}", file=sys.stderr)
            ok = False
        return 0 if ok else 1
    if args.cmd == "model":
        try:
            _download_model()
        except Exception as e:
            print(f"模型下載失敗：{e}", file=sys.stderr)
            return 1
        return 0

    if args.cmd == "library":
        from .library import Library
        with Library() as lib:
            if args.lib_cmd == "stats":
                rows = lib.stats()
                for c, e, n in rows:
                    print(f"{c:<14}{e:<10}{n}")
                print(f"合計 {lib.count()} 張")
            elif args.lib_cmd == "search":
                res = lib.query(args.character, args.emotion, args.keyword, args.limit)
                for a in res:
                    print(f"#{a.id:<5}{a.character:<12}{a.emotion:<9}{'透明' if a.has_alpha else '不透明'}  {a.file}  [{a.tags}]")
                print(f"找到 {len(res)} 張（最多列 {args.limit} 張）")
            else:
                for f in args.files:
                    aid, method = lib.import_image(f, args.character, args.emotion, args.tags, args.cutout)
                    print(f"已加入 #{aid}（去背：{method}）：{f}")
        return 0
    if args.cmd == "sfx":
        from . import voices
        if args.action == "download":
            res = voices.download_open_source_sfx()
            print(f"音效包完成：新下載 {res['downloaded']}、跳過 {res['skipped']}、失敗 {res['failed']}")
            return 0 if res["failed"] == 0 else 1
        files = voices.list_sfx()
        for f in files:
            print(f.relative_to(voices.SFX_DIR).as_posix())
        print(f"共 {len(files)} 個音效檔；內建 {len(voices.WOJAK_PRESETS)} 組 Wojak 語音預設")
        return 0
    if args.cmd == "generate":
        from .library import Library
        from .scriptgen import generate_offline_yaml
        with Library() as lib:
            assets = lib.list_characters(order_by_count=True)
        yml = generate_offline_yaml(args.topic, theme=args.theme, lines=args.lines,
                                    assets=assets or None, mouth=not args.no_mouth)
        if args.out:
            Path(args.out).write_text(yml, encoding="utf-8")
            print(f"已產生劇本：{args.out}")
        else:
            print(yml)
        return 0
    if args.cmd == "dataset":
        from . import dataset
        p = dataset.plan(limit=limit_bytes())
        if args.action == "download":
            dataset.download(p)
        return 0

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
        from .assets import AssetResolver
        res = AssetResolver()
        used = {(ln.who, ln.emotion) for s in script.scenes for ln in s.lines}
        missing = 0
        for who, emo in sorted(used):
            ch = script.characters[who]
            res.character_image(ch.asset, emo, who)
            r = res.report[(ch.asset, emo)]
            mark = "OK" if r.source != "placeholder" and r.exact else ("近似" if r.source != "placeholder" else "缺")
            missing += r.source == "placeholder"
            print(f"  [{mark}] {ch.name}（{ch.asset}）{emo}：{r.detail}")
        res.close()
        print("素材全部找到" if not missing else f"有 {missing} 個角色表情找不到素材，會用暫用圖")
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
