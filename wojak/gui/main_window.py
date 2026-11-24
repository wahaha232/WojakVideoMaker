"""主視窗：劇情、角色設定、素材庫、預覽、輸出五個分頁（D5 先做前兩個）。"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QTabWidget

from .. import __version__
from ..assets import AssetResolver
from .characters_page import CharactersPage
from .library_page import LibraryPage
from .script_page import EXAMPLES, ScriptPage


def _todo(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setAlignment(Qt.AlignCenter)
    lbl.setStyleSheet("color: #888; font-size: 16px;")
    return lbl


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
        self.tabs.addTab(_todo("預覽頁：排程 D7（12/2）"), "預覽")
        self.tabs.addTab(_todo("輸出頁：排程 D7（12/2）"), "輸出")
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
        self.statusBar().showMessage("劇情格式正確" if script else "劇情尚未通過檢查")

    def _on_library_changed(self):
        # 素材庫變動後，重新找角色圖
        if self._resolver:
            self._resolver.close()
            self._resolver = None
        self.characters_page.refresh_previews()

    def closeEvent(self, e):
        if self._resolver:
            self._resolver.close()
        self.library_page.close()
        super().closeEvent(e)


def run(argv=None) -> int:
    import sys
    app = QApplication(argv or sys.argv)
    w = MainWindow()
    example = EXAMPLES / "第一天上班.yaml"
    if example.exists():
        w.script_page.load_file(example)
    w.show()
    return app.exec()
