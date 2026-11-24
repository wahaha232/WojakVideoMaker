r"""介面冒煙測試：真的開啟主視窗、載入範例、檢查、切換分頁並截圖到 tmp/gui/。
用法：.venv\Scripts\python tools\gui_smoke.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from wojak.gui.main_window import MainWindow  # noqa: E402
from wojak.gui.script_page import EXAMPLES  # noqa: E402

out = ROOT / "tmp" / "gui"
out.mkdir(parents=True, exist_ok=True)
app = QApplication(sys.argv)
w = MainWindow()
w.show()
w.script_page.load_file(EXAMPLES / "第一天上班.yaml")
results = []


def step1():
    w.grab().save(str(out / "1_script_ok.png"))
    results.append(("劇情頁正確", w.script_page.script is not None, w.script_page.scenes.topLevelItemCount()))
    # 故意改壞
    w.script_page.set_text(w.script_page.editor.toPlainText().replace("who: boss", "who: nobody", 1))
    w.grab().save(str(out / "2_script_error.png"))
    results.append(("錯誤偵測", w.script_page.script is None, w.script_page.errors.count()))
    w.script_page.load_file(EXAMPLES / "第一天上班.yaml")
    w.tabs.setCurrentIndex(1)
    QTimer.singleShot(500, step2)


def step2():
    p = w.characters_page
    results.append(("角色列數", p.table.rowCount() == 3, p.table.rowCount()))
    w.grab().save(str(out / "3_characters.png"))
    # 改顯示名稱後套用，確認劇情頁更新
    p.table.cellWidget(0, 1).setText("菜鳥")
    from PySide6.QtWidgets import QMessageBox
    QMessageBox.information = lambda *a, **k: None
    p.apply()
    s = w.script_page.script
    results.append(("套用到劇情", s is not None and s.characters["doomer"].name == "菜鳥",
                    s.characters["doomer"].name if s else None))
    # 試聽（真的呼叫 edge-tts）
    p.preview_voice(1)
    w.tabs.setCurrentIndex(2)
    QTimer.singleShot(300, step_lib)


def step_lib():
    lp = w.library_page
    lp.keyword.setText("chad")
    lp.search()
    n_chad = lp.grid.count()
    results.append(("素材搜尋 chad", n_chad > 0, n_chad))
    lp.keyword.setText("")
    lp.emotion.setCurrentIndex(lp.emotion.findData("cry"))
    n_cry = lp.grid.count()
    ok = n_cry > 0 and all(lp.lib.get(lp.grid.item(i).data(0x0100)).emotion == "cry" for i in range(n_cry))
    results.append(("表情篩選 cry", ok, n_cry))
    lp.grid.setCurrentRow(0)
    w.grab().save(str(out / "4_library.png"))
    # 匯入測試圖（白底），確認搜得到，再移除
    src = ROOT / "tmp" / "cut" / "white_bg.jpg"
    res = lp.import_files([str(src)], "smoketest", "smile", "gui smoke", "white")
    lp.emotion.setCurrentIndex(0)
    lp.keyword.setText("smoketest")
    lp.search()
    found = lp.grid.count()
    lp.grid.setCurrentRow(0)
    w.grab().save(str(out / "5_library_import.png"))
    a = lp.selected()
    results.append(("匯入＋去背", found == 1 and a is not None and a.has_alpha, res))
    lp.lib.remove(a.id, delete_file=True)
    lp.search()
    results.append(("移除", lp.grid.count() == 0 and not a.path(lp.lib.root).exists(), lp.grid.count()))
    lp.keyword.setText("")
    lp.search()
    QTimer.singleShot(7000, step3)


def step3():
    st = w.characters_page.play_status.text()
    results.append(("試聽", st.startswith("播放中"), st[:80]))
    for r in results:
        print(("通過" if r[1] else "失敗"), r[0], r[2])
    app.quit()


QTimer.singleShot(800, step1)
app.exec()
sys.exit(0 if all(r[1] for r in results) else 1)
