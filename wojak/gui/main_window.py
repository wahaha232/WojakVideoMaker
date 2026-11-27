"""主視窗：劇情、角色設定、素材庫、預覽、輸出五個分頁。"""
from __future__ import annotations

from pathlib import Path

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

    def closeEvent(self, e):
        if not self.script_page.maybe_discard():
            e.ignore()
            return
        w = self.output_page.worker
        if w and w.isRunning():
            w.cancel()                      # 先請背景算圖中止，最多等 8 秒，不再卡 60 秒
            if not w.wait(8000):
                w.terminate()
                w.wait(1000)
        if self._resolver:
            self._resolver.close()
        self.library_page.close()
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
    out.mkdir(parents=True, exist_ok=True)
    result = {"app_dir": str(paths.APP_DIR), "bundle_dir": str(paths.BUNDLE_DIR),
              "script_ok": w.script_page.script is not None}
    try:
        w.grab().save(str(out / "window.png"))
        from ..assets import AssetResolver
        from ..render import render_video
        res = AssetResolver()
        logs = []
        mp4 = render_video(w.script_page.script, out / "render", log=logs.append, resolver=res)
        res.close()
        result.update(mp4=str(mp4), mp4_size=mp4.stat().st_size, log=logs[-3:])
        from ..cutout import remove_background_ai  # noqa: F401  確認 rembg 有被打包
        result["rembg_import"] = True
    except Exception:
        result["error"] = traceback.format_exc()
    (out / "selftest.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    app.quit()
