"""劇情頁：貼上／開啟 YAML、檢查格式、顯示場景列表。"""
from __future__ import annotations

from .. import paths

from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QMessageBox,
                               QPlainTextEdit, QPushButton, QSpinBox, QSplitter, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from ..prompt import build_prompt, extract_yaml
from ..script import Script, ScriptError, load_script_text
from ..scriptgen import THEMES, generate_llm_yaml, generate_offline_yaml

EXAMPLES = paths.EXAMPLES_DIR


class ScriptPage(QWidget):
    script_changed = Signal(object)   # Script 或 None（格式錯誤時）

    def __init__(self, parent=None):
        super().__init__(parent)
        self.path: Path | None = None
        self.script: Script | None = None
        self._dirty = False
        self._loading = False

        self.editor = QPlainTextEdit()
        self.editor.setFont(QFont("Consolas", 11))
        self.editor.setPlaceholderText("把 ChatGPT / Gemini 產生的 YAML 劇情貼在這裡……")
        self.editor.textChanged.connect(self._on_text_changed)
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
        btn_gen = QPushButton("✨ 腳本產生器…")
        btn_gen.setToolTip("內建開源 Wojak 範本引擎（離線可用）或呼叫本機／開源 LLM 產生劇本")
        btn_gen.clicked.connect(self.open_generator)
        btn_prompt = QPushButton("複製提示詞範本…")
        btn_prompt.setToolTip("複製後貼到 ChatGPT / Gemini，它會照格式寫出劇情")
        btn_prompt.clicked.connect(self.copy_prompt)
        btn_paste = QPushButton("從剪貼簿貼上")
        btn_paste.setToolTip("貼上 ChatGPT / Gemini 的回覆，會自動取出 YAML 區塊")
        btn_paste.clicked.connect(self.paste_clipboard)
        top = QHBoxLayout()
        for b in (btn_gen, btn_prompt, btn_paste, btn_open, btn_save, btn_save_as, btn_check):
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
        self._loading = True
        try:
            self.editor.setPlainText(self.path.read_text(encoding="utf-8-sig"))
        finally:
            self._loading = False
        self._dirty = False
        self.file_label.setText(str(self.path))
        self.check()

    def open_dialog(self):
        if self._dirty and not self.ask_discard():
            return
        f, _ = QFileDialog.getOpenFileName(self, "開啟劇情", str(self.path.parent if self.path else EXAMPLES),
                                           "YAML 劇情 (*.yaml *.yml);;所有檔案 (*)")
        if f:
            self.load_file(f)

    def save(self):
        if not self.path:
            return self.save_as()
        self.path.write_text(self.editor.toPlainText(), encoding="utf-8")
        self._dirty = False
        self.file_label.setText(str(self.path))

    def save_as(self):
        f, _ = QFileDialog.getSaveFileName(self, "另存劇情", str(self.path or EXAMPLES / "新劇情.yaml"),
                                           "YAML 劇情 (*.yaml)")
        if f:
            self.path = Path(f)
            self.save()

    def open_generator(self):
        if self._dirty and not self.ask_discard():
            return
        from ..library import Library
        with Library() as lib:
            assets = lib.list_characters(order_by_count=True)
        dlg = ScriptGeneratorDialog(assets or None, self)
        if dlg.exec() == QDialog.Accepted and dlg.generated_yaml:
            self.set_text(dlg.generated_yaml)
            self.status.setText("已套用腳本產生器產生的劇本（可直接預覽或微調台詞）")

    def copy_prompt(self, topic: str | None = None) -> str | None:
        if topic is None:
            topic, ok = QInputDialog.getText(self, "劇情提示詞", "影片主題（例如：第一次去健身房）：")
            if not ok:
                return None
        from ..library import Library
        with Library() as lib:
            assets = lib.list_characters(order_by_count=True)
        text = build_prompt(topic, assets=assets or None)
        QApplication.clipboard().setText(text)
        self.status.setText("提示詞已複製，貼到 ChatGPT / Gemini 後，把回覆複製回來按「從剪貼簿貼上」")
        return text

    def paste_clipboard(self):
        text = QApplication.clipboard().text()
        if not text.strip():
            return
        if self._dirty and not self.ask_discard():
            return
        self.set_text(extract_yaml(text))

    def set_text(self, text: str) -> None:
        self.editor.setPlainText(text)
        self._dirty = True
        self.check()

    # ---- 檢查 ----
    def _on_text_changed(self):
        if not self._loading:
            self._dirty = True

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
        return QMessageBox.question(self, "確認", "目前的劇情還沒存檔，確定要繼續（未存檔的修改會消失）嗎？") == QMessageBox.Yes

    def maybe_discard(self) -> bool:
        """有未存檔修改時詢問；回傳 True 表示可以繼續（存檔或使用者同意放棄）。"""
        return True if not self._dirty else self.ask_discard()


class _LLMGenerateWorker(QThread):
    done = Signal(str, str)  # (yaml_text, error)

    def __init__(self, topic: str, base_url: str, model: str, api_key: str,
                 lines: int, assets: list[str] | None, mouth: bool, parent=None):
        super().__init__(parent)
        self.args = (topic, base_url, model, api_key, lines, assets, mouth)

    def run(self):
        try:
            text = generate_llm_yaml(*self.args)
            self.done.emit(text, "")
        except Exception as e:
            self.done.emit("", str(e))


class ScriptGeneratorDialog(QDialog):
    """內建腳本產生器對話框：支援離線開源範本引擎與開源 LLM API（Ollama 等）。"""

    def __init__(self, assets: list[str] | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Wojak 腳本產生器（開源資源）")
        self.resize(520, 380)
        self.assets = assets
        self.generated_yaml = ""
        self._worker: _LLMGenerateWorker | None = None
        self._settings = QSettings("WojakVideoMaker", "ScriptGenerator")

        self.mode = QComboBox()
        self.mode.addItem("離線開源範本引擎（免 API Key，立即產生）", "offline")
        self.mode.addItem("開源 LLM API（Ollama / LM Studio / Groq 等）", "llm")
        self.mode.currentIndexChanged.connect(self._sync_mode)

        self.topic = QLineEdit()
        self.topic.setPlaceholderText("輸入影片主題（例：星期一不想上班、跟風買股票）")

        self.theme = QComboBox()
        for t in THEMES:
            self.theme.addItem(t.label, t.key)

        self.lines = QSpinBox()
        self.lines.setRange(1, 999)
        self.lines.setValue(9)

        self.mouth = QCheckBox("自動開啟角色嘴巴動畫（mouth: true）")
        self.mouth.setChecked(True)

        self.base_url = QLineEdit(self._settings.value("base_url", "http://localhost:11434/v1"))
        self.model = QLineEdit(self._settings.value("model", "qwen2.5:7b"))
        self.api_key = QLineEdit(self._settings.value("api_key", ""))
        self.api_key.setEchoMode(QLineEdit.Password)
        self.api_key.setPlaceholderText("本機 Ollama 可留白")

        form = QFormLayout()
        form.addRow("產生模式：", self.mode)
        form.addRow("影片主題：", self.topic)
        form.addRow("開源風格範本：", self.theme)
        form.addRow("台詞句數：", self.lines)
        form.addRow("", self.mouth)
        form.addRow("LLM API 網址：", self.base_url)
        form.addRow("模型名稱：", self.model)
        form.addRow("API Key（選填）：", self.api_key)

        self.status = QLabel("提示：離線模式會自動搭配素材庫角色與 Wojak 語音包。")
        self.status.setWordWrap(True)

        self.btn_go = QPushButton("產生劇本")
        self.btn_go.clicked.connect(self._generate)
        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(self.reject)
        btns = QHBoxLayout()
        btns.addStretch()
        btns.addWidget(self.btn_go)
        btns.addWidget(btn_cancel)

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.status)
        lay.addStretch()
        lay.addLayout(btns)
        self._sync_mode()

    def _sync_mode(self):
        is_llm = self.mode.currentData() == "llm"
        self.theme.setEnabled(not is_llm)
        self.base_url.setEnabled(is_llm)
        self.model.setEnabled(is_llm)
        self.api_key.setEnabled(is_llm)

    def _generate(self):
        topic = self.topic.text().strip()
        if self.mode.currentData() == "offline":
            try:
                self.generated_yaml = generate_offline_yaml(
                    topic=topic,
                    theme=self.theme.currentData(),
                    lines=self.lines.value(),
                    assets=self.assets,
                    mouth=self.mouth.isChecked(),
                )
            except Exception as e:
                QMessageBox.warning(self, "產生失敗", str(e))
                return
            self.accept()
            return

        if not topic:
            QMessageBox.warning(self, "缺少主題", "使用 LLM 模式時請輸入影片主題。")
            return
        self._settings.setValue("base_url", self.base_url.text().strip())
        self._settings.setValue("model", self.model.text().strip())
        self._settings.setValue("api_key", self.api_key.text().strip())
        self.btn_go.setEnabled(False)
        self.status.setText("正在呼叫開源 LLM 產生劇本，請稍候……")
        w = _LLMGenerateWorker(
            topic, self.base_url.text().strip(), self.model.text().strip(),
            self.api_key.text().strip(), self.lines.value(), self.assets,
            self.mouth.isChecked(), self,
        )
        w.done.connect(self._on_llm_done)
        self._worker = w
        w.start()

    def _on_llm_done(self, text: str, err: str):
        self.btn_go.setEnabled(True)
        if err:
            self.status.setText(f"<span style='color:#c0392b'>產生失敗：{err}</span>")
            return
        self.generated_yaml = text
        self.accept()

    def reject(self):
        if self._worker and self._worker.isRunning():
            self._worker.wait(1000)
        super().reject()
