"""劇情頁：貼上／開啟 YAML、檢查格式、顯示場景列表。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPlainTextEdit,
                               QPushButton, QSplitter, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from ..script import Script, ScriptError, load_script_text

EXAMPLES = Path(__file__).resolve().parent.parent.parent / "examples"


class ScriptPage(QWidget):
    script_changed = Signal(object)   # Script 或 None（格式錯誤時）

    def __init__(self, parent=None):
        super().__init__(parent)
        self.path: Path | None = None
        self.script: Script | None = None

        self.editor = QPlainTextEdit()
        self.editor.setFont(QFont("Consolas", 11))
        self.editor.setPlaceholderText("把 ChatGPT / Gemini 產生的 YAML 劇情貼在這裡……")
        self.editor.textChanged.connect(self._schedule_check)
        self._timer = QTimer(self, singleShot=True, interval=600, timeout=self.check)

        btn_open = QPushButton("開啟…")
        btn_open.clicked.connect(self.open_dialog)
        btn_save = QPushButton("儲存")
        btn_save.clicked.connect(self.save)
        btn_save_as = QPushButton("另存新檔…")
        btn_save_as.clicked.connect(self.save_as)
        btn_check = QPushButton("檢查格式")
        btn_check.clicked.connect(self.check)
        top = QHBoxLayout()
        for b in (btn_open, btn_save, btn_save_as, btn_check):
            top.addWidget(b)
        top.addStretch()
        self.file_label = QLabel("（未存檔）")
        top.addWidget(self.file_label)

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.errors = QListWidget()
        self.scenes = QTreeWidget()
        self.scenes.setHeaderLabels(["場景", "內容"])
        self.scenes.setColumnWidth(0, 160)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(self.status)
        rl.addWidget(QLabel("格式問題"))
        rl.addWidget(self.errors, 1)
        rl.addWidget(QLabel("場景列表"))
        rl.addWidget(self.scenes, 3)

        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.editor)
        split.addWidget(right)
        split.setSizes([620, 520])

        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(split, 1)

    # ---- 檔案 ----
    def load_file(self, path: str | Path) -> None:
        self.path = Path(path)
        self.editor.setPlainText(self.path.read_text(encoding="utf-8-sig"))
        self.file_label.setText(str(self.path))
        self.check()

    def open_dialog(self):
        f, _ = QFileDialog.getOpenFileName(self, "開啟劇情", str(self.path.parent if self.path else EXAMPLES),
                                           "YAML 劇情 (*.yaml *.yml);;所有檔案 (*)")
        if f:
            self.load_file(f)

    def save(self):
        if not self.path:
            return self.save_as()
        self.path.write_text(self.editor.toPlainText(), encoding="utf-8")
        self.file_label.setText(str(self.path))

    def save_as(self):
        f, _ = QFileDialog.getSaveFileName(self, "另存劇情", str(self.path or EXAMPLES / "新劇情.yaml"),
                                           "YAML 劇情 (*.yaml)")
        if f:
            self.path = Path(f)
            self.save()

    def set_text(self, text: str) -> None:
        self.editor.setPlainText(text)
        self.check()

    # ---- 檢查 ----
    def _schedule_check(self):
        self._timer.start()

    def check(self) -> Script | None:
        self._timer.stop()
        self.errors.clear()
        self.scenes.clear()
        text = self.editor.toPlainText()
        if not text.strip():
            self.status.setText("尚未輸入劇情")
            self.script = None
            self.script_changed.emit(None)
            return None
        try:
            s = load_script_text(text)
        except ScriptError as e:
            self.errors.addItems(e.errors)
            self.status.setText(f"<span style='color:#c0392b'>格式有 {len(e.errors)} 個問題</span>")
            self.script = None
            self.script_changed.emit(None)
            return None
        self.script = s
        n_lines = sum(len(x.lines) for x in s.scenes)
        self.status.setText(f"<span style='color:#27ae60'>格式正確</span>：「{s.title}」，"
                            f"{len(s.characters)} 個角色、{len(s.scenes)} 個場景、{n_lines} 句台詞")
        for i, sc in enumerate(s.scenes, 1):
            if sc.type == "card":
                QTreeWidgetItem(self.scenes, [f"{i}. 字卡", sc.text + (f"（{sc.subtext}）" if sc.subtext else "")])
            else:
                item = QTreeWidgetItem(self.scenes, [f"{i}. 對話", f"背景：{sc.background or '預設'}，{len(sc.lines)} 句"])
                for ln in sc.lines:
                    name = s.characters[ln.who].name
                    QTreeWidgetItem(item, [f"{name}（{ln.emotion}）", ln.text])
                item.setExpanded(True)
        self.script_changed.emit(s)
        return s

    def ask_discard(self) -> bool:
        return QMessageBox.question(self, "確認", "目前的劇情還沒存檔，確定要覆蓋嗎？") == QMessageBox.Yes
