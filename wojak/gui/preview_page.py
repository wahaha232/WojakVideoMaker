"""預覽頁：逐場景（每句台詞）預覽畫面，可以單獨重新產生。

預覽不呼叫配音（不需要網路），字幕列顯示整句台詞；實際影片的字幕會依配音逐句切換。
"""
from __future__ import annotations

from collections import OrderedDict

from PIL.ImageQt import ImageQt
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                               QSplitter, QVBoxLayout, QWidget)

from .. import compose
from ..render import draw_subtitle
from ..script import Script


class PreviewPage(QWidget):
    CACHE_LIMIT = 30   # 1920x1080 的 QPixmap 很占記憶體，只留最近 30 格

    def __init__(self, resolver_factory, reset_resolver, parent=None):
        super().__init__(parent)
        self.resolver_factory = resolver_factory
        self.reset_resolver = reset_resolver
        self.script: Script | None = None
        self.cache: OrderedDict[int, QPixmap] = OrderedDict()
        self.items: list[tuple[int, int | None]] = []   # (場景索引, 台詞索引或 None)
        self.burn_subtitles = False                     # 與輸出頁「燒入底部字幕」同步

        self.list = QListWidget()
        self.list.currentRowChanged.connect(self.show_row)
        self.view = QLabel("請先在「劇情」頁輸入正確的劇情")
        self.view.setAlignment(Qt.AlignCenter)
        self.view.setMinimumSize(640, 360)
        self.view.setStyleSheet("background: #1e1e1e;")
        self.caption = QLabel()
        btn_one = QPushButton("重新產生這一格")
        btn_one.clicked.connect(self.regenerate_current)
        btn_all = QPushButton("全部重新產生（重新讀取素材庫）")
        btn_all.clicked.connect(self.regenerate_all)
        bar = QHBoxLayout()
        bar.addWidget(self.caption, 1)
        bar.addWidget(btn_one)
        bar.addWidget(btn_all)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(self.view, 1)
        rl.addLayout(bar)
        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.list)
        split.addWidget(right)
        split.setSizes([300, 980])
        lay = QVBoxLayout(self)
        lay.addWidget(split)

    def set_script(self, script: Script | None) -> None:
        self.script = script
        self.cache.clear()
        self.items.clear()
        self.list.clear()
        if not script:
            self.view.setText("請先在「劇情」頁輸入正確的劇情")
            self.view.setPixmap(QPixmap())
            return
        for i, sc in enumerate(script.scenes):
            if sc.type == "card":
                self.items.append((i, None))
                QListWidgetItem(f"{i + 1}. 字卡：{sc.text}", self.list)
            else:
                for j, ln in enumerate(sc.lines):
                    self.items.append((i, j))
                    QListWidgetItem(f"{i + 1}-{j + 1}. {script.characters[ln.who].name}：{ln.text}", self.list)

    def render_row(self, row: int):
        i, j = self.items[row]
        sc = self.script.scenes[i]
        if j is None:
            img = compose.render_card(sc)
        else:
            ch = self.script.characters[sc.lines[j].who]
            mouth = 0.6 if ch.mouth is not None else None
            img = compose.render_dialog_line(self.script, sc, j, resolver=self.resolver_factory(), mouth=mouth)
            if self.burn_subtitles:
                img = draw_subtitle(img, sc.lines[j].text)
        return QPixmap.fromImage(ImageQt(img.convert("RGBA")))

    def set_burn_subtitles(self, on: bool) -> None:
        """輸出頁勾選變動時同步；設定不同就清快取，讓預覽與 MP4 一致。"""
        on = bool(on)
        if on == self.burn_subtitles:
            return
        self.burn_subtitles = on
        self.cache.clear()
        row = self.list.currentRow()
        if row >= 0:
            self.show_row(row)

    def _remember(self, row: int, pix: QPixmap) -> None:
        self.cache[row] = pix
        self.cache.move_to_end(row)
        while len(self.cache) > self.CACHE_LIMIT:
            self.cache.popitem(last=False)   # 淘汰最久沒顯示的

    def show_row(self, row: int):
        if not self.script or row < 0 or row >= len(self.items):
            return
        if row not in self.cache:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                pix = self.render_row(row)
            finally:
                QApplication.restoreOverrideCursor()
            self._remember(row, pix)
        else:
            self.cache.move_to_end(row)
        self._show(self.cache[row])
        i, j = self.items[row]
        sc = self.script.scenes[i]
        if j is None:
            self.caption.setText(f"場景 {i + 1}：字卡，{sc.duration:.1f} 秒")
        else:
            ln = sc.lines[j]
            r = self.resolver_factory().report.get((self.script.characters[ln.who].asset, ln.emotion))
            src = f"素材：{r.detail}" if r else ""
            self.caption.setText(f"場景 {i + 1} 第 {j + 1} 句（{ln.emotion}）　{src}")

    def _show(self, pix: QPixmap):
        self.view.setPixmap(pix.scaled(self.view.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        row = self.list.currentRow()
        if row in self.cache:
            self._show(self.cache[row])

    def regenerate_current(self):
        row = self.list.currentRow()
        if row < 0:
            return
        self.cache.pop(row, None)
        self.show_row(row)

    def regenerate_all(self):
        self.reset_resolver()
        self.cache.clear()
        self.show_row(max(self.list.currentRow(), 0))
