"""角色設定頁：每個角色對應的素材、聲音，可以預覽圖、試聽聲音，改完套用回劇情。"""
from __future__ import annotations

import sys

import yaml
from PIL.ImageQt import ImageQt
from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget,
                               QVBoxLayout, QWidget)

from ..script import EMOTIONS, Script

# 常用中文聲音（2026-11-24 實測：zh-TW-YunJheNeural 多數句子失敗，所以不列為預設）
VOICES = [
    ("zh-TW-HsiaoChenNeural", "台灣 女 曉臻"),
    ("zh-TW-HsiaoYuNeural", "台灣 女 曉雨"),
    ("zh-TW-YunJheNeural", "台灣 男 雲哲（目前不穩定）"),
    ("zh-CN-YunxiNeural", "大陸 男 雲希"),
    ("zh-CN-YunjianNeural", "大陸 男 雲健"),
    ("zh-CN-YunyangNeural", "大陸 男 雲揚（新聞）"),
    ("zh-CN-XiaoxiaoNeural", "大陸 女 曉曉"),
    ("zh-CN-XiaoyiNeural", "大陸 女 曉伊"),
    ("zh-HK-WanLungNeural", "香港 男 雲龍"),
    ("zh-HK-HiuGaaiNeural", "香港 女 曉佳"),
]
SAMPLE_TEXT = "你好，這是我的聲音試聽。"


class _Signals(QObject):
    done = Signal(str, str)      # (wav 路徑, 錯誤訊息)


class _SpeakJob(QRunnable):
    def __init__(self, text: str, voice: str):
        super().__init__()
        self.text, self.voice = text, voice
        self.signals = _Signals()

    def run(self):
        from .. import tts
        try:
            sp = tts.speak(self.text, self.voice)
            self.signals.done.emit(str(sp.wav), "")
        except Exception as e:  # 網路或 edge-tts 問題
            self.signals.done.emit("", str(e))


def play_wav(path: str) -> None:
    if sys.platform == "win32":
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)


class CharactersPage(QWidget):
    apply_requested = Signal(str)   # 套用後的新 YAML 文字

    COLS = ["代號", "顯示名稱", "素材（名稱或 #編號）", "聲音", "預覽", "試聽"]

    def __init__(self, resolver_factory, parent=None):
        super().__init__(parent)
        self.resolver_factory = resolver_factory
        self.script: Script | None = None
        self.yaml_text = ""
        self.pool = QThreadPool.globalInstance()
        self._jobs: list[_SpeakJob] = []

        self.info = QLabel("請先在「劇情」頁輸入正確的劇情")
        self.table = QTableWidget(0, len(self.COLS))
        self.table.setHorizontalHeaderLabels(self.COLS)
        self.table.verticalHeader().setDefaultSectionSize(130)
        for i, w in enumerate((100, 120, 180, 330, 140, 90)):
            self.table.setColumnWidth(i, w)
        self.emotion = QComboBox()
        self.emotion.addItems(EMOTIONS)
        self.emotion.currentTextChanged.connect(lambda _: self.refresh_previews())
        self.sample = QLineEdit(SAMPLE_TEXT)
        btn_apply = QPushButton("套用到劇情")
        btn_apply.clicked.connect(self.apply)
        self.play_status = QLabel()

        bar = QHBoxLayout()
        bar.addWidget(QLabel("預覽表情："))
        bar.addWidget(self.emotion)
        bar.addSpacing(20)
        bar.addWidget(QLabel("試聽句子："))
        bar.addWidget(self.sample, 1)
        bar.addWidget(btn_apply)

        lay = QVBoxLayout(self)
        lay.addWidget(self.info)
        lay.addLayout(bar)
        lay.addWidget(self.table, 1)
        lay.addWidget(self.play_status)

    def set_script(self, script: Script | None, yaml_text: str) -> None:
        self.script, self.yaml_text = script, yaml_text
        self.table.setRowCount(0)
        if not script:
            self.info.setText("請先在「劇情」頁輸入正確的劇情")
            return
        self.info.setText(f"「{script.title}」的角色（改完按「套用到劇情」；注意：套用會重新排版 YAML，註解會消失）")
        self.table.setRowCount(len(script.characters))
        for r, ch in enumerate(script.characters.values()):
            key = QLabel(ch.key)
            key.setAlignment(Qt.AlignCenter)
            self.table.setCellWidget(r, 0, key)
            name = QLineEdit(ch.name)
            self.table.setCellWidget(r, 1, name)
            asset = QLineEdit(ch.asset)
            asset.editingFinished.connect(self.refresh_previews)
            self.table.setCellWidget(r, 2, asset)
            voice = QComboBox()
            voice.setEditable(True)
            for v, label in VOICES:
                voice.addItem(f"{label}｜{v}", v)
            idx = voice.findData(ch.voice)
            if idx < 0:
                voice.addItem(ch.voice, ch.voice)
                idx = voice.count() - 1
            voice.setCurrentIndex(idx)
            self.table.setCellWidget(r, 3, voice)
            pic = QLabel()
            pic.setAlignment(Qt.AlignCenter)
            self.table.setCellWidget(r, 4, pic)
            btn = QPushButton("▶ 試聽")
            btn.clicked.connect(lambda _=False, row=r: self.preview_voice(row))
            self.table.setCellWidget(r, 5, btn)
        self.refresh_previews()

    def _voice(self, row: int) -> str:
        cb: QComboBox = self.table.cellWidget(row, 3)
        data = cb.currentData()
        text = cb.currentText().split("｜")[-1].strip()
        return data if data and cb.currentText().endswith(data) else text

    def refresh_previews(self):
        if not self.script:
            return
        resolver = self.resolver_factory()
        emo = self.emotion.currentText()
        for r, ch in enumerate(self.script.characters.values()):
            asset = self.table.cellWidget(r, 2).text().strip() or ch.asset
            img = resolver.character_image(asset, emo, ch.key)
            r_info = resolver.report.get((asset, emo))
            pix = QPixmap.fromImage(ImageQt(img)).scaled(120, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            lbl: QLabel = self.table.cellWidget(r, 4)
            lbl.setPixmap(pix)
            if r_info:
                lbl.setToolTip(f"{r_info.source}：{r_info.detail}")

    def preview_voice(self, row: int):
        voice = self._voice(row)
        self.play_status.setText(f"產生試聽中（{voice}）……")
        job = _SpeakJob(self.sample.text().strip() or SAMPLE_TEXT, voice)
        job.signals.done.connect(lambda wav, err, job=job: self._finish_job(job, wav, err))
        self._jobs.append(job)
        self.pool.start(job)

    def _finish_job(self, job: "_SpeakJob", wav: str, err: str):
        if job in self._jobs:
            self._jobs.remove(job)
        self._on_voice(wav, err)

    def _on_voice(self, wav: str, err: str):
        if err:
            self.play_status.setText(f"<span style='color:#c0392b'>試聽失敗：{err}</span>")
            return
        self.play_status.setText(f"播放中：{wav}")
        play_wav(wav)

    def apply(self):
        if not self.script:
            return
        data = yaml.safe_load(self.yaml_text)
        chars = data.get("characters", {})
        for r, key in enumerate(self.script.characters):
            asset = self.table.cellWidget(r, 2).text().strip()
            if not asset:
                QMessageBox.warning(self, "素材不能空白",
                                    f"角色「{key}」的素材不能空白。\n請填角色名稱、#編號或圖檔路徑。")
                return
            c = chars.setdefault(key, {})
            c["asset"] = asset
            c["voice"] = self._voice(r)
            c["name"] = self.table.cellWidget(r, 1).text().strip() or key
        text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=200)
        self.apply_requested.emit(text)
        QMessageBox.information(self, "已套用", "角色設定已套用到劇情。")
