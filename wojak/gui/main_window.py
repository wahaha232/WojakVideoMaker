"""主視窗：劇情、角色設定、素材庫、預覽、輸出五個分頁。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton, QTabWidget, QVBoxLayout)

from .. import __version__, paths, updater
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
        icon_path = paths.BUNDLE_DIR / "assets" / "icon" / "wojak.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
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
        self._update_check_worker: _UpdateCheckWorker | None = None
        self._latest_release: updater.ReleaseInfo | None = None

        btn_update = QPushButton(f"v{__version__}｜檢查更新")
        btn_update.setFlat(True)
        btn_update.clicked.connect(self.open_update_dialog)
        self.statusBar().addPermanentWidget(btn_update)
        self._btn_update = btn_update
        self.statusBar().showMessage("就緒")

        help_menu = self.menuBar().addMenu("說明")
        act_update = help_menu.addAction("檢查雲端更新…")
        act_update.triggered.connect(self.open_update_dialog)
        act_about = help_menu.addAction("關於 WOJAK 影片產生器")
        act_about.triggered.connect(self._show_about)

    def start_background_update_check(self) -> None:
        if self._update_check_worker and self._update_check_worker.isRunning():
            return
        w = _UpdateCheckWorker(self)
        w.done.connect(self._on_bg_update_checked)
        self._update_check_worker = w
        w.start()

    def _on_bg_update_checked(self, has_new: bool, info, _err: str) -> None:
        if has_new and info is not None:
            self._latest_release = info
            self._btn_update.setText(f"有新版本 v{info.version}！")
            self.statusBar().showMessage(f"發現雲端新版本 v{info.version}，可點右下角按鈕更新", 10000)

    def open_update_dialog(self) -> None:
        dlg = UpdateDialog(self, cached_info=self._latest_release)
        if dlg.exec() == QDialog.Accepted and dlg.should_restart:
            self._closing_confirmed = True
            self.close()

    def _show_about(self) -> None:
        QMessageBox.information(
            self,
            "關於 WOJAK 影片產生器",
            f"WOJAK 影片產生器 v{__version__}\n\n"
            f"更新來源：GitHub ({updater.DEFAULT_REPO})\n"
            f"功能：YAML 劇本、內建腳本產生器、Wojak 語音包、嘴巴動畫、雲端更新",
        )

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
        if self._update_check_worker and self._update_check_worker.isRunning():
            self._update_check_worker.wait(1500)
        if self._resolver:
            self._resolver.close()
            self._resolver = None
        super().closeEvent(e)


def run(argv=None) -> int:
    import sys
    app = QApplication(argv or sys.argv)
    args = argv or sys.argv
    icon_path = paths.BUNDLE_DIR / "assets" / "icon" / "wojak.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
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
    else:
        QTimer.singleShot(2500, w.start_background_update_check)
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


class _UpdateCheckWorker(QThread):
    done = Signal(bool, object, str)  # (has_new, ReleaseInfo | None, error)

    def run(self):
        try:
            has_new, info = updater.check_update()
            self.done.emit(has_new, info, "")
        except Exception as e:
            self.done.emit(False, None, str(e))


class _UpdateDownloadWorker(QThread):
    progress = Signal(int, int)
    done = Signal(str, str)  # (zip_path, error)

    def __init__(self, info: updater.ReleaseInfo, parent=None):
        super().__init__(parent)
        self.info = info

    def run(self):
        try:
            path = updater.download_update(self.info, progress=lambda d, t: self.progress.emit(d, t))
            self.done.emit(str(path), "")
        except Exception as e:
            self.done.emit("", str(e))


class UpdateDialog(QDialog):
    """雲端更新對話框：顯示最新版本資訊、下載並套用更新（保留素材庫與輸出）。"""

    def __init__(self, parent=None, cached_info: updater.ReleaseInfo | None = None):
        super().__init__(parent)
        self.setWindowTitle("雲端更新")
        self.resize(500, 360)
        self.should_restart = False
        self._info = cached_info
        self._check_worker: _UpdateCheckWorker | None = None
        self._dl_worker: _UpdateDownloadWorker | None = None

        self.header = QLabel(f"目前版本：<b>v{__version__}</b>")
        self.status = QLabel("正在檢查雲端最新版本……")
        self.status.setWordWrap(True)
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.notes.setPlaceholderText("版本更新說明")
        self.bar = QProgressBar()
        self.bar.setVisible(False)

        self.btn_check = QPushButton("重新檢查")
        self.btn_check.clicked.connect(self._start_check)
        self.btn_install = QPushButton("立即下載並更新")
        self.btn_install.setEnabled(False)
        self.btn_install.clicked.connect(self._start_download)
        btn_close = QPushButton("關閉")
        btn_close.clicked.connect(self.reject)

        btns = QHBoxLayout()
        btns.addWidget(self.btn_check)
        btns.addStretch()
        btns.addWidget(self.btn_install)
        btns.addWidget(btn_close)

        lay = QVBoxLayout(self)
        lay.addWidget(self.header)
        lay.addWidget(self.status)
        lay.addWidget(self.notes, 1)
        lay.addWidget(self.bar)
        lay.addLayout(btns)

        if cached_info and updater.is_newer(cached_info.version):
            self._show_info(True, cached_info, "")
        else:
            self._start_check()

    def _start_check(self):
        self.btn_check.setEnabled(False)
        self.btn_install.setEnabled(False)
        self.status.setText("正在連線 GitHub Releases 檢查更新……")
        w = _UpdateCheckWorker(self)
        w.done.connect(self._show_info)
        self._check_worker = w
        w.start()

    def _show_info(self, has_new: bool, info, err: str):
        self.btn_check.setEnabled(True)
        if err:
            self.status.setText(f"<span style='color:#c0392b'>{err}</span>")
            return
        if info is None:
            self.status.setText("雲端目前尚未發布任何正式版本（Release）。")
            return
        self._info = info
        self.notes.setPlainText(info.notes or f"版本 {info.tag}（{info.asset_name or '無附件'}）")
        if has_new:
            mb = f"（{info.asset_size / 1048576:.1f} MB）" if info.asset_size else ""
            self.status.setText(f"<span style='color:#27ae60'>發現新版本 v{info.version}</span> {mb}")
            self.btn_install.setEnabled(bool(info.download_url or info.api_asset_url))
        else:
            self.status.setText(f"目前已是最新版本（雲端最新：v{info.version}）。")
            self.btn_install.setEnabled(False)

    def _start_download(self):
        if not self._info:
            return
        self.btn_check.setEnabled(False)
        self.btn_install.setEnabled(False)
        self.bar.setVisible(True)
        self.bar.setRange(0, 0)
        self.status.setText("正在下載更新檔並驗證 SHA256……")
        w = _UpdateDownloadWorker(self._info, self)
        w.progress.connect(self._on_progress)
        w.done.connect(self._on_downloaded)
        self._dl_worker = w
        w.start()

    def _on_progress(self, done: int, total: int):
        if total > 0:
            self.bar.setRange(0, 100)
            self.bar.setValue(min(100, int(done * 100 / total)))
            self.status.setText(f"下載中：{done / 1048576:.1f} / {total / 1048576:.1f} MB")

    def _on_downloaded(self, zip_path: str, err: str):
        if err:
            self.bar.setVisible(False)
            self.btn_check.setEnabled(True)
            self.btn_install.setEnabled(True)
            self.status.setText(f"<span style='color:#c0392b'>下載失敗：{err}</span>")
            return
        if not paths.FROZEN:
            self.status.setText(f"更新檔已下載至：{zip_path}（開發模式請以 git pull 或手動解壓更新）")
            self.btn_check.setEnabled(True)
            return
        try:
            updater.launch_updater(Path(zip_path))
        except Exception as e:
            self.status.setText(f"<span style='color:#c0392b'>啟動更新程式失敗：{e}</span>")
            self.btn_check.setEnabled(True)
            return
        QMessageBox.information(self, "準備套用更新",
                                "更新檔已驗證完成！程式將自動關閉、套用新版並重新啟動（素材庫與輸出皆會保留）。")
        self.should_restart = True
        self.accept()

    def closeEvent(self, e):
        for w in (self._check_worker, self._dl_worker):
            if w and w.isRunning():
                w.wait(2000)
        super().closeEvent(e)

    def reject(self):
        for w in (self._check_worker, self._dl_worker):
            if w and w.isRunning():
                w.wait(2000)
        super().reject()
