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
    txt = w.script_page.copy_prompt("第一次去健身房")
    results.append(("複製提示詞", "健身房" in QApplication.clipboard().text() and "asset" in txt, len(txt)))
    keep = w.script_page.editor.toPlainText()
    QApplication.clipboard().setText("好的，以下是劇本：\n```yaml\n" + keep + "```\n希望你喜歡！")
    w.script_page.paste_clipboard()
    results.append(("從剪貼簿貼上（含說明文字）", w.script_page.script is not None, w.script_page.status.text()[-30:]))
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
    # 手動標表情（下拉選單＋儲存）
    lp.ed_emotion.setCurrentText("angry")
    lp.save_selected()
    lp.grid.setCurrentRow(0)
    a = lp.selected()
    results.append(("修改表情", a is not None and a.emotion == "angry", a.emotion if a else None))
    lp.set_character_default()
    d = lp.lib.character_default("smoketest")
    results.append(("設為角色預設圖", d is not None and d.id == a.id, (a.id, d.id if d else None)))
    lp.lib.remove(a.id, delete_file=True)
    lp.search()
    results.append(("移除（含清除預設圖）", lp.grid.count() == 0 and not a.path(lp.lib.root).exists()
                    and lp.lib.character_default("smoketest") is None, lp.grid.count()))
    lp.keyword.setText("")
    lp.search()
    QTimer.singleShot(7000, step3)


def step3():
    st = w.characters_page.play_status.text()
    results.append(("試聽", st.startswith("播放中"), st[:80]))
    # 預覽頁
    w.tabs.setCurrentIndex(3)
    pp = w.preview_page
    results.append(("預覽列表", pp.list.count() == 9, pp.list.count()))
    pp.list.setCurrentRow(2)
    ok = 2 in pp.cache and not pp.cache[2].isNull() and pp.cache[2].width() == 1920
    pp.regenerate_current()
    results.append(("預覽＋重新產生", ok and 2 in pp.cache, pp.caption.text()[:60]))
    QTimer.singleShot(300, step_preview_shot)


def step_preview_shot():
    w.grab().save(str(out / "6_preview.png"))
    # 輸出頁：真的算圖
    w.tabs.setCurrentIndex(4)
    op = w.output_page
    op.out_dir.setText(str(ROOT / "tmp" / "gui_render"))
    op.start()
    results.append(("背景執行緒啟動", op.worker.isRunning(), ""))
    QTimer.singleShot(1500, lambda: (w.grab().save(str(out / "7_output_running.png")), wait_output(0)))


def wait_output(n):
    op = w.output_page
    if op.worker.isRunning() and n < 240:
        QTimer.singleShot(500, lambda: wait_output(n + 1))
        return
    w.grab().save(str(out / "8_output_done.png"))
    mp4 = op.last_mp4
    import subprocess
    from wojak.tts import ffmpeg_exe
    info = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", mp4 or "none"], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stderr if mp4 else ""
    dur = [ln.strip() for ln in info.splitlines() if "Duration" in ln]
    results.append(("縮圖＋上傳文字", op.thumb.pixmap() is not None and not op.thumb.pixmap().isNull()
                    and "【標籤】" in op.upload.toPlainText(), op.upload.toPlainText()[:20]))
    results.append(("輸出 MP4", bool(mp4) and Path(mp4).exists() and op.bar.value() == op.bar.maximum(),
                    (mp4, dur[:1], f"進度 {op.bar.value()}/{op.bar.maximum()}")))
    finish()


def finish():
    for r in results:
        print(("通過" if r[1] else "失敗"), r[0], r[2])
    app.quit()


QTimer.singleShot(800, step1)
app.exec()
sys.exit(0 if all(r[1] for r in results) else 1)
