"""輸出頁：在背景執行緒算出 MP4，顯示進度條和紀錄。"""
from __future__ import annotations

from .. import paths

import os
import shutil
import threading
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QThread, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout, QWidget)

from ..script import Script

OUTPUT_ROOT = paths.OUTPUT_DIR
SETTINGS = QSettings("WojakVideoMaker", "WojakVideoMaker")


class RenderWorker(QThread):
    log = Signal(str)
    progress = Signal(int, int)
    finished_ok = Signal(str)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, script: Script, out_dir: Path, burn_subtitles: bool = False):
        super().__init__()
        self.script, self.out_dir = script, out_dir
        self.burn_subtitles = burn_subtitles
        self.cancel_event = threading.Event()

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        from ..assets import AssetResolver
        from ..render import RenderCancelled, render_video
        resolver = None   # 這個執行緒自己的 SQLite 連線
        try:
            resolver = AssetResolver()
            mp4 = render_video(self.script, self.out_dir, log=self.log.emit,
                               progress=lambda a, b: self.progress.emit(a, b), resolver=resolver,
                               burn_subtitles=self.burn_subtitles, cancel_event=self.cancel_event)
            self.finished_ok.emit(str(mp4))
        except RenderCancelled:
            self.cancelled.emit()
        except Exception as e:      # 包含 AssetResolver 初始化失敗，一定要回報給 GUI
            self.failed.emit(str(e))
        finally:
            if resolver is not None:
                resolver.close()


class OutputPage(QWidget):
    render_done = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.script: Script | None = None
        self.worker: RenderWorker | None = None
        self.last_mp4: str | None = None
        self._run_out_dir: Path | None = None   # 本次算圖實際使用的資料夾（取消時用它清理）

        self.out_dir = QLineEdit()
        btn_browse = QPushButton("選擇資料夾…")
        btn_browse.clicked.connect(self.browse)
        self.btn_render = QPushButton("開始算圖")
        self.btn_render.clicked.connect(self.start)
        self.btn_cancel = QPushButton("取消算圖")
        self.btn_cancel.clicked.connect(self.cancel)
        self.btn_cancel.setEnabled(False)
        self.btn_open = QPushButton("開啟輸出資料夾")
        self.btn_open.clicked.connect(self.open_folder)
        self.btn_open.setEnabled(False)
        self.burn_subtitles = QCheckBox("燒入底部字幕")
        self.burn_subtitles.setToolTip("關閉時對話框仍顯示台詞，SRT 照常輸出（預設關閉）")
        self.burn_subtitles.setChecked(SETTINGS.value("output/burn_subtitles", False, type=bool))
        self.burn_subtitles.toggled.connect(
            lambda on: SETTINGS.setValue("output/burn_subtitles", bool(on)))
        self.bar = QProgressBar()
        self.bar.setRange(0, 1)
        self.bar.setValue(0)
        self.status = QLabel("請先在「劇情」頁輸入正確的劇情")
        self.logbox = QPlainTextEdit()
        self.logbox.setReadOnly(True)
        self.thumb = QLabel("（算完後顯示縮圖）")
        self.thumb.setAlignment(Qt.AlignCenter)
        self.thumb.setFixedSize(480, 270)
        self.thumb.setStyleSheet("background: #1e1e1e;")
        self.upload = QPlainTextEdit()
        self.upload.setReadOnly(True)
        self.upload.setPlaceholderText("算完後顯示上傳用的標題、說明、標籤")
        btn_copy = QPushButton("複製上傳文字")
        btn_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.upload.toPlainText()))

        row = QHBoxLayout()
        row.addWidget(QLabel("輸出資料夾："))
        row.addWidget(self.out_dir, 1)
        row.addWidget(btn_browse)
        row2 = QHBoxLayout()
        row2.addWidget(self.btn_render)
        row2.addWidget(self.btn_cancel)
        row2.addWidget(self.bar, 1)
        row2.addWidget(self.burn_subtitles)
        row2.addWidget(self.btn_open)
        lay = QVBoxLayout(self)
        lay.addLayout(row)
        lay.addLayout(row2)
        lay.addWidget(self.status)
        bottom = QHBoxLayout()
        bottom.addWidget(self.logbox, 1)
        side = QVBoxLayout()
        side.addWidget(self.thumb)
        side.addWidget(self.upload, 1)
        side.addWidget(btn_copy)
        bottom.addLayout(side)
        lay.addLayout(bottom, 1)
        self.set_script(None)

    def set_script(self, script: Script | None):
        self.script = script
        busy = self.worker is not None and self.worker.isRunning()
        self.btn_render.setEnabled(script is not None and not busy)
        if script:
            if not busy:  # 算圖中不要覆蓋使用者可能已改過的輸出路徑
                self.out_dir.setText(str(OUTPUT_ROOT / paths.safe_slug(script.title)))
                self.status.setText(f"準備算出「{script.title}」（需要網路產生配音）")
        elif not busy:
            self.status.setText("請先在「劇情」頁輸入正確的劇情")

    def browse(self):
        d = QFileDialog.getExistingDirectory(self, "選擇輸出資料夾", self.out_dir.text() or str(OUTPUT_ROOT))
        if d:
            self.out_dir.setText(d)

    def start(self):
        if not self.script or (self.worker and self.worker.isRunning()):
            return
        text = self.out_dir.text().strip()
        if not text:
            self.status.setText("<span style='color:#c0392b'>請先選擇輸出資料夾</span>")
            QMessageBox.warning(self, "輸出資料夾", "輸出資料夾不能空白，請先選擇資料夾。")
            return
        out = Path(text).expanduser().resolve()
        try:
            out.mkdir(parents=True, exist_ok=True)
            probe = out / ".write_test"
            probe.write_bytes(b"")
            probe.unlink()
        except OSError as e:
            self.status.setText(f"<span style='color:#c0392b'>輸出資料夾無法寫入：{e}</span>")
            QMessageBox.warning(self, "輸出資料夾", f"無法寫入這個資料夾：\n{out}\n\n{e}")
            return
        self.logbox.clear()
        self.upload.clear()
        self.thumb.setPixmap(QPixmap())
        self.thumb.setText("（算圖中……）")
        self.bar.setRange(0, 1)
        self.bar.setValue(0)
        self.btn_render.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.btn_open.setEnabled(False)
        self.status.setText("算圖中……")
        self._run_out_dir = out
        self.worker = RenderWorker(self.script, out, self.burn_subtitles.isChecked())
        self.worker.log.connect(self.logbox.appendPlainText)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_ok.connect(self._on_done)
        self.worker.failed.connect(self._on_failed)
        self.worker.cancelled.connect(self._on_cancelled)
        self.worker.start()

    def cancel(self):
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.btn_cancel.setEnabled(False)
            self.status.setText("取消中……")

    @staticmethod
    def _cleanup_partial(folder: Path):
        for name in ("frames", "frames.txt", "audio.wav", "subtitles.srt"):
            p = folder / name
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            else:
                p.unlink(missing_ok=True)
        for p in folder.glob(".*.tmp.mp4"):
            p.unlink(missing_ok=True)

    def _on_cancelled(self):
        # 用「這次算圖實際的資料夾」清理；使用者在算圖中改輸入框也不會清錯地方
        folder = (self.worker.out_dir if self.worker is not None else None) or self._run_out_dir
        if folder is not None:
            self._cleanup_partial(folder)
        self.status.setText("已取消算圖（未留下半成品）")
        self.bar.setRange(0, 1)
        self.bar.setValue(0)
        self.btn_render.setEnabled(self.script is not None)
        self.btn_cancel.setEnabled(False)
        self.btn_open.setEnabled(bool(self.last_mp4))

    def _on_progress(self, done: int, total: int):
        self.bar.setRange(0, total)
        self.bar.setValue(done)

    def _on_done(self, mp4: str):
        self.last_mp4 = mp4
        self.status.setText(f"<span style='color:#27ae60'>完成</span>：{mp4}")
        self.btn_render.setEnabled(self.script is not None)
        self.btn_cancel.setEnabled(False)
        self.btn_open.setEnabled(True)
        folder = Path(mp4).parent
        if (folder / "thumbnail.jpg").exists():
            self.thumb.setPixmap(QPixmap(str(folder / "thumbnail.jpg")).scaled(
                480, 270, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.thumb.setText("（縮圖產生失敗，影片仍可用）")
        if (folder / "upload_info.txt").exists():
            self.upload.setPlainText((folder / "upload_info.txt").read_text(encoding="utf-8"))
        else:
            self.upload.setPlainText("（上傳文字產生失敗，影片仍可用）")
        self.render_done.emit(mp4)

    def _on_failed(self, err: str):
        self.status.setText(f"<span style='color:#c0392b'>失敗</span>：{err}")
        self.logbox.appendPlainText("失敗：" + err)
        self.btn_render.setEnabled(self.script is not None)
        self.btn_cancel.setEnabled(False)

    def open_folder(self):
        if self.last_mp4:
            os.startfile(str(Path(self.last_mp4).parent))
