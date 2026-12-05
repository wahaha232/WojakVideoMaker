"""素材庫頁：搜尋、縮圖、匯入（自動去背）、修改角色／表情／標籤、移除。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QProgressDialog, QPushButton, QSplitter, QVBoxLayout, QWidget)

from ..library import Library
from ..script import EMOTIONS

CUTOUT_METHODS = [("auto", "自動判斷"), ("white", "白底轉透明（快）"), ("ai", "AI 去背（rembg）"), ("keep", "不去背")]


class ImportDialog(QDialog):
    def __init__(self, files: list[str], characters: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"匯入 {len(files)} 張圖片")
        self.character = QComboBox()
        self.character.setEditable(True)
        self.character.addItems(characters)
        self.emotion = QComboBox()
        self.emotion.addItems(EMOTIONS)
        self.tags = QLineEdit()
        self.method = QComboBox()
        for k, label in CUTOUT_METHODS:
            self.method.addItem(label, k)
        form = QFormLayout(self)
        form.addRow("角色", self.character)
        form.addRow("表情", self.emotion)
        form.addRow("標籤（空白分隔）", self.tags)
        form.addRow("去背", self.method)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)


class ImportWorker(QThread):
    """背景匯入＋去背，避免 rembg（首次推論／下載模型）凍結主視窗。"""
    progress = Signal(int, int)
    results = Signal(list)

    def __init__(self, files: list[str], character: str, emotion: str, tags: str, method: str, parent=None):
        super().__init__(parent)
        self.files, self.character, self.emotion = files, character, emotion
        self.tags, self.method = tags, method

    def run(self):
        from ..library import Library
        out: list[str] = []
        lib = None
        try:
            lib = Library()                      # 背景執行緒自己的 SQLite 連線
            for i, f in enumerate(self.files, 1):
                if self.isInterruptionRequested():
                    out.append("（已取消）")
                    break
                try:
                    aid, used = lib.import_image(f, self.character, self.emotion, self.tags, self.method)
                    out.append(f"#{aid}（{used}）{Path(f).name}")
                except Exception as e:
                    out.append(f"失敗：{Path(f).name}：{e}")
                self.progress.emit(i, len(self.files))
        except Exception as e:      # 例如素材庫打不開：也要回報，不能讓進度對話框卡住
            out.append(f"匯入失敗：{e}")
        finally:
            if lib:
                lib.close()
        self.results.emit(out)


class LibraryPage(QWidget):
    library_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.lib = Library()
        self.import_worker: ImportWorker | None = None
        self._import_dialog: QProgressDialog | None = None
        self._import_show_message = False
        self._lib_closed = False

        self.keyword = QLineEdit()
        self.keyword.setPlaceholderText("關鍵字（檔名、角色、標籤，可用空白分隔多個）")
        self.keyword.returnPressed.connect(self.search)
        self.character = QComboBox()
        self.emotion = QComboBox()
        self.emotion.addItem("全部表情", "")
        for e in EMOTIONS:
            self.emotion.addItem(e, e)
        self.character.currentIndexChanged.connect(self.search)
        self.emotion.currentIndexChanged.connect(self.search)
        self.show_hidden = QCheckBox("顯示已隱藏")
        self.show_hidden.toggled.connect(self.search)
        btn_search = QPushButton("搜尋")
        btn_search.clicked.connect(self.search)
        btn_import = QPushButton("匯入圖片…")
        btn_import.clicked.connect(self.import_dialog)
        btn_scan = QPushButton("重新掃描素材庫")
        btn_scan.clicked.connect(self.rescan)
        bar = QHBoxLayout()
        bar.addWidget(self.keyword, 1)
        bar.addWidget(self.character)
        bar.addWidget(self.emotion)
        bar.addWidget(self.show_hidden)
        bar.addWidget(btn_search)
        bar.addSpacing(16)
        bar.addWidget(btn_import)
        bar.addWidget(btn_scan)

        self.grid = QListWidget()
        self.grid.setViewMode(QListWidget.IconMode)
        self.grid.setIconSize(QSize(128, 128))
        self.grid.setGridSize(QSize(150, 165))
        self.grid.setResizeMode(QListWidget.Adjust)
        self.grid.setMovement(QListWidget.Static)
        self.grid.setUniformItemSizes(True)
        self.grid.currentItemChanged.connect(self._on_select)

        # 右側詳細資料
        self.preview = QLabel("（選一張素材）")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(300, 300)
        self.preview.setStyleSheet("background: #3a3a3a;")
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.ed_character = QLineEdit()
        self.ed_emotion = QComboBox()
        self.ed_emotion.addItems(EMOTIONS)
        self.ed_tags = QLineEdit()
        btn_save = QPushButton("儲存修改")
        btn_save.clicked.connect(self.save_selected)
        btn_copy = QPushButton("複製編號（貼到角色設定）")
        btn_copy.clicked.connect(self.copy_id)
        btn_default = QPushButton("設為角色預設圖")
        btn_default.clicked.connect(self.set_character_default)
        btn_clear_default = QPushButton("清除角色預設圖")
        btn_clear_default.clicked.connect(self.clear_character_default)
        btn_hide = QPushButton("隱藏／取消隱藏（隱藏的不會被自動挑選）")
        btn_hide.clicked.connect(self.toggle_hidden)
        btn_remove = QPushButton("從素材庫移除")
        btn_remove.clicked.connect(self.remove_selected)
        form = QFormLayout()
        form.addRow("角色", self.ed_character)
        form.addRow("表情", self.ed_emotion)
        form.addRow("標籤", self.ed_tags)
        side = QWidget()
        sl = QVBoxLayout(side)
        sl.addWidget(self.preview)
        sl.addWidget(self.info)
        sl.addLayout(form)
        for b in (btn_save, btn_copy, btn_default, btn_clear_default, btn_hide, btn_remove):
            sl.addWidget(b)
        sl.addStretch()

        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.grid)
        split.addWidget(side)
        split.setSizes([880, 340])
        self.count_label = QLabel()

        lay = QVBoxLayout(self)
        lay.addLayout(bar)
        lay.addWidget(split, 1)
        lay.addWidget(self.count_label)
        self.reload_characters()
        self.search()

    def characters(self) -> list[str]:
        return self.lib.list_characters(include_hidden=True)

    def reload_characters(self):
        cur = self.character.currentData()
        self.character.blockSignals(True)
        self.character.clear()
        self.character.addItem("全部角色", "")
        for c in self.characters():
            self.character.addItem(c, c)
        i = self.character.findData(cur)
        self.character.setCurrentIndex(max(i, 0))
        self.character.blockSignals(False)

    def search(self):
        kw = self.keyword.text().strip()
        if kw.startswith("#") and kw[1:].isdigit():   # #編號直接查那一張
            one = self.lib.get(int(kw[1:]))
            res = [one] if one else []
        else:
            res = self.lib.query(self.character.currentData() or None, self.emotion.currentData() or None,
                                 kw, limit=600, include_hidden=self.show_hidden.isChecked())
        self.grid.clear()
        for a in res:
            item = QListWidgetItem(QIcon(str(self.lib.root / a.thumb)) if a.thumb else QIcon(),
                                   f"#{a.id} {a.character}\n{a.emotion}")
            item.setData(Qt.UserRole, a.id)
            item.setToolTip(f"{a.file}\n標籤：{a.tags}")
            self.grid.addItem(item)
        self.count_label.setText(f"顯示 {len(res)} 張（素材庫共 {self.lib.count()} 張，最多顯示 600 張）")

    def selected(self):
        it = self.grid.currentItem()
        return self.lib.get(it.data(Qt.UserRole)) if it else None

    def rescan(self):
        """把資料夾裡還沒索引的圖補進素材庫（例如下載或手動複製進來的圖）。"""
        if self.import_worker and self.import_worker.isRunning():
            QMessageBox.information(self, "匯入進行中", "請等目前的圖片匯入完成後再重新掃描。")
            return
        from ..dataset import character_for_path
        self.count_label.setText("掃描素材庫……")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            added = self.lib.sync_missing(lambda rel: character_for_path(rel))
        finally:
            QApplication.restoreOverrideCursor()
        self.reload_characters()
        self.search()
        self.library_changed.emit()
        self.count_label.setText(f"掃描完成：新增 {added} 張。顯示 {self.grid.count()} 張"
                                 f"（素材庫共 {self.lib.count()} 張）")

    def _on_select(self, *_):
        a = self.selected()
        if not a:
            return
        pix = QPixmap(str(a.path(self.lib.root)))
        self.preview.setPixmap(pix.scaled(300, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        default = self.lib.character_default(a.character)
        if default and default.id == a.id:
            default_text = "<br><b>此角色的預設圖</b>"
        elif default:
            default_text = f"<br>此角色的預設圖：#{default.id}"
        else:
            default_text = ""
        self.info.setText(f"<b>#{a.id}</b>　{a.width}×{a.height}　{'透明背景' if a.has_alpha else '不透明'}{'　<b>已隱藏</b>' if a.hidden else ''}<br>"
                          f"來源：{a.source}<br>{a.file}{default_text}")
        self.ed_character.setText(a.character)
        self.ed_emotion.setCurrentText(a.emotion)
        self.ed_tags.setText(a.tags)

    def save_selected(self):
        a = self.selected()
        if not a:
            return
        self.lib.set_tags(a.id, self.ed_character.text(), self.ed_emotion.currentText(), self.ed_tags.text())
        self.reload_characters()
        self.search()
        self.library_changed.emit()

    def toggle_hidden(self):
        a = self.selected()
        if not a:
            return
        self.lib.set_hidden(a.id, not a.hidden)
        row = self.grid.currentRow()
        self.search()
        self.grid.setCurrentRow(min(row, self.grid.count() - 1))
        self.library_changed.emit()

    def copy_id(self):
        a = self.selected()
        if a:
            QApplication.clipboard().setText(f"#{a.id}")

    def set_character_default(self):
        a = self.selected()
        if not a:
            return
        self.lib.set_character_default(a.character, a.id)
        self._on_select()
        self.library_changed.emit()

    def clear_character_default(self):
        a = self.selected()
        if not a:
            return
        self.lib.clear_character_default(a.character)
        self._on_select()
        self.library_changed.emit()

    def remove_selected(self):
        a = self.selected()
        if not a:
            return
        manual = a.source.startswith("manual")
        msg = f"從素材庫移除 #{a.id}？"
        if manual:
            msg += "\n（這是手動匯入的圖，會連同素材庫裡的複本一起刪除；原始檔案不受影響）"
        else:
            msg += "\n（只移除索引，下載的圖檔保留在 assets/library/hf）"
        if QMessageBox.question(self, "確認移除", msg) != QMessageBox.Yes:
            return
        self.lib.remove(a.id, delete_file=manual)
        self.search()
        self.library_changed.emit()

    def import_files(self, files: list[str], character: str, emotion: str, tags: str, method: str,
                     show_message: bool = False) -> ImportWorker | None:
        """背景匯入；回傳 worker 方便測試／呼叫端等待。匯入期間主視窗仍可操作。"""
        if not files:
            return None
        if self.import_worker and self.import_worker.isRunning():
            return self.import_worker
        worker = ImportWorker(files, character, emotion, tags, method, self)
        dialog = QProgressDialog(f"匯入 {len(files)} 張圖片（去背中）……", "取消", 0, len(files), self)
        dialog.setWindowTitle("匯入圖片")
        dialog.setWindowModality(Qt.WindowModal)
        dialog.setMinimumDuration(0)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.setValue(0)
        worker.progress.connect(lambda done, _total: dialog.setValue(done))
        dialog.canceled.connect(worker.requestInterruption)
        worker.results.connect(self._import_done)
        worker.finished.connect(self._import_finished)
        self.import_worker = worker
        self._import_dialog = dialog
        self._import_show_message = show_message
        dialog.show()
        worker.start()
        return worker

    def _import_done(self, results: list[str]):
        self.reload_characters()
        self.search()
        self.library_changed.emit()
        if self._import_show_message:
            QMessageBox.information(self, "匯入結果", "\n".join(results))
            self._import_show_message = False

    def _import_finished(self):
        if self._import_dialog:
            self._import_dialog.close()
            self._import_dialog.deleteLater()
            self._import_dialog = None
        worker = self.import_worker
        self.import_worker = None
        if worker:
            worker.deleteLater()

    def import_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(self, "選擇圖片", "", "圖片 (*.png *.jpg *.jpeg *.webp *.gif)")
        if not files:
            return
        dlg = ImportDialog(files, self.characters(), self)
        if dlg.exec() != QDialog.Accepted or not dlg.character.currentText().strip():
            return
        self.import_files(files, dlg.character.currentText().strip(), dlg.emotion.currentText(),
                          dlg.tags.text(), dlg.method.currentData(), show_message=True)

    def shutdown(self) -> bool:
        """釋放背景匯入與 SQLite。還沒停止就回傳 False，由呼叫端稍後再試。"""
        w = self.import_worker
        if w and w.isRunning():
            w.requestInterruption()
            if not w.wait(8000):
                return False
        if not self._lib_closed:
            self.lib.close()
            self._lib_closed = True
        return True
