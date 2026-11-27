"""主視窗：劇情、角色設定、素材庫、預覽、輸出五個分頁。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMainWindow, QTabWidget

from .. import __version__
from ..assets import AssetResolver
from .characters_page import CharactersPage
from .library_page import LibraryPage
from .output_page import OutputPage
from .preview_page import PreviewPage
from .script_page import EXAMPLES, ScriptPage


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"WOJAK 影片產生器 {__version__}")
        self.resize(1280, 820)
        self._resolver: AssetResolver | None = None
        self._close_pending = False
        self._closing_confirmed = False

        self.tabs = QTabWidget()
        self.script_page = ScriptPage()
        self.characters_page = CharactersPage(self.resolver)
        self.tabs.addTab(self.script_page, "劇情")
        self.tabs.addTab(self.characters_page, "角色設定")
        self.library_page = LibraryPage()
        self.tabs.addTab(self.library_page, "素材庫")
        self.preview_page = PreviewPage(self.resolver, self.reset_resolver)
        self.tabs.addTab(self.preview_page, "預覽")
        self.output_page = OutputPage()
        self.tabs.addTab(self.output_page, "輸出")
        self.preview_page.set_burn_subtitles(self.output_page.burn_subtitles.isChecked())
        self.output_page.burn_subtitles.toggled.connect(self.preview_page.set_burn_subtitles)
        self.setCentralWidget(self.tabs)

        self.script_page.script_changed.connect(self._on_script)
        self.characters_page.apply_requested.connect(self.script_page.set_text)
        self.library_page.library_changed.connect(self._on_library_changed)
        self.statusBar().showMessage("就緒")

    def resolver(self) -> AssetResolver:
        if self._resolver is None:
            self._resolver = AssetResolver()
        return self._resolver

    def _on_script(self, script):
        self.characters_page.set_script(script, self.script_page.editor.toPlainText())
        self.preview_page.set_script(script)
        self.output_page.set_script(script)
        self.statusBar().showMessage("劇情格式正確" if script else "劇情尚未通過檢查")

    def reset_resolver(self):
        if self._resolver:
            self._resolver.close()
            self._resolver = None

    def _on_library_changed(self):
        # 素材庫變動後，重新找角色圖
        self.reset_resolver()
        self.characters_page.refresh_previews()
        self.preview_page.set_script(self.script_page.script)

    def _retry_close(self):
        if self._close_pending:
            self._close_pending = False
            QTimer.singleShot(0, self.close)

    def closeEvent(self, e):
        if self._close_pending:             # 已經在等背景工作收尾，不要重複觸發
            e.ignore()
            return
        if not self._closing_confirmed:
            if not self.script_page.maybe_discard():
                e.ignore()
                return
            self._closing_confirmed = True

        w = self.output_page.worker
        if w and w.isRunning():
            w.cancel()                      # 先請背景算圖中止；不用 terminate() 殺執行緒
            w.wait(8000)
            if w.isRunning():
                self._close_pending = True
                self.statusBar().showMessage("算圖正在停止，完成後會自動關閉……")
                w.finished.connect(self._retry_close)
                e.ignore()
                return
        if not self.library_page.shutdown():
            iw = self.library_page.import_worker
            self._close_pending = True
            if iw and iw.isRunning():
                self.statusBar().showMessage("素材匯入正在停止，完成後會自動關閉……")
                iw.finished.connect(self._retry_close)
            else:                            # 剛好收尾，下一輪事件迴圈再關
                QTimer.singleShot(0, self._retry_close)
            e.ignore()
            return
        if self._resolver:
            self._resolver.close()
            self._resolver = None
        super().closeEvent(e)


def run(argv=None) -> int:
    import sys
    app = QApplication(argv or sys.argv)
    args = argv or sys.argv
    selftest_out: Path | None = None
    if "--selftest" in args:
        idx = args.index("--selftest")
        if idx + 1 >= len(args):
            print("--selftest 需要輸出資料夾參數，例如：--selftest tmp\\exe_selftest", file=sys.stderr)
            return 2
        selftest_out = Path(args[idx + 1])
    w = MainWindow()
    example = EXAMPLES / "第一天上班.yaml"
    if example.exists():
        w.script_page.load_file(example)
    w.show()
    if selftest_out is not None:
        from PySide6.QtCore import QTimer
        QTimer.singleShot(1000, lambda: _selftest(app, w, selftest_out))
    return app.exec()


def _selftest(app, w, out: Path) -> None:
    """打包版驗證用：真的算出範例 MP4、截圖、把結果寫進 selftest.json 後關閉。"""
    import json
    import traceback

    from .. import paths
    result = {"app_dir": str(paths.APP_DIR), "bundle_dir": str(paths.BUNDLE_DIR),
              "script_ok": w.script_page.script is not None, "ok": False}
    ok = False
    res = None
    try:
        out.mkdir(parents=True, exist_ok=True)
        w.grab().save(str(out / "window.png"))
        from ..assets import AssetResolver
        from ..render import render_video
        res = AssetResolver()
        logs = []
        mp4 = render_video(w.script_page.script, out / "render", log=logs.append, resolver=res)
        if not mp4.exists() or mp4.stat().st_size == 0:
            raise RuntimeError("selftest 沒有產生 MP4")
        result.update(mp4=str(mp4), mp4_size=mp4.stat().st_size, log=logs[-3:])
        from ..cutout import remove_background_ai  # noqa: F401  確認 rembg 有被打包
        result["rembg_import"] = True
        result["ok"] = True
        ok = True
    except Exception:
        result["error"] = traceback.format_exc()
    finally:
        if res is not None:
            res.close()
        try:
            out.mkdir(parents=True, exist_ok=True)
            (out / "selftest.json").write_text(json.dumps(result, ensure_ascii=False, indent=1),
                                               encoding="utf-8")
        except OSError:
            pass      # 連輸出資料夾都不能寫：ExitCode 會是 1，建置腳本會失敗
    app.exit(0 if ok else 1)
