r"""介面冒煙測試：真的開啟主視窗、載入範例、檢查、切換分頁並截圖到 tmp/gui/。
用法：.venv\Scripts\python tools\gui_smoke.py

除了基本操作，也涵蓋 2026-11-27 的修正：背景匯入、預覽字幕同步、未存檔提醒、
試聽工作清理、空素材阻擋、算圖取消與不留半成品。
"""
import shutil
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageChops, ImageDraw  # noqa: E402
from PySide6.QtCore import QThread, QTimer  # noqa: E402
from PySide6.QtGui import QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox  # noqa: E402

from wojak.gui.main_window import MainWindow  # noqa: E402
from wojak.gui.preview_page import PreviewPage  # noqa: E402
from wojak.gui.script_page import EXAMPLES  # noqa: E402
from wojak.script import load_script_text  # noqa: E402

out = ROOT / "tmp" / "gui"
out.mkdir(parents=True, exist_ok=True)
app = QApplication(sys.argv)
w = MainWindow()
w.show()
w.script_page.load_file(EXAMPLES / "第一天上班.yaml")
results = []


def add(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("通過" if ok else "失敗"), name, detail, flush=True)


def guard(fn):
    """Qt 回呼裡的例外若沒接住會讓事件迴圈停住；這裡印出來並結束。"""
    def wrapped(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception:
            import traceback
            traceback.print_exc()
            print("步驟發生例外，中止", flush=True)
            app.exit(2)
    return wrapped


def make_white_image(path: Path) -> None:
    img = Image.new("RGB", (600, 400), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.ellipse((150, 80, 450, 360), fill=(30, 30, 30))
    d.rectangle((280, 30, 330, 70), fill=(200, 40, 40))
    img.save(path, quality=90)


def step1():
    sp = w.script_page
    w.grab().save(str(out / "1_script_ok.png"))
    add("劇情頁正確", sp.script is not None, sp.scenes.topLevelItemCount())
    txt = sp.copy_prompt("第一次去健身房")
    add("複製提示詞", "健身房" in QApplication.clipboard().text() and "asset" in txt, len(txt))
    keep = sp.editor.toPlainText()
    QApplication.clipboard().setText("好的，以下是劇本：\n```yaml\n" + keep + "```\n希望你喜歡！")
    sp.paste_clipboard()
    add("從剪貼簿貼上（含說明文字）", sp.script is not None, sp.status.text()[-30:])
    # 故意改壞
    sp.set_text(sp.editor.toPlainText().replace("who: boss", "who: nobody", 1))
    w.grab().save(str(out / "2_script_error.png"))
    add("錯誤偵測", sp.script is None, sp.errors.count())

    # 未存檔提醒（P1-6）：取消時不覆蓋、同意時才覆蓋；關閉視窗也會詢問
    sp.load_file(EXAMPLES / "第一天上班.yaml")
    sp.editor.setPlainText(sp.editor.toPlainText() + "\n# 未存檔的修改\n")
    before = sp.editor.toPlainText()
    QApplication.clipboard().setText("title: 貼上測試\ncharacters:\n  a: {asset: wojak, voice: zh-TW-HsiaoChenNeural, name: 阿明}\n"
                                     "scenes:\n  - {type: card, text: 嗨}\n")
    orig_question = QMessageBox.question
    orig_open = QFileDialog.getOpenFileName
    opened = {"called": False}

    def fake_open(*a, **k):
        opened["called"] = True
        return "", ""

    QFileDialog.getOpenFileName = fake_open
    QMessageBox.question = lambda *a, **k: QMessageBox.No
    try:
        sp.paste_clipboard()
        add("未存檔貼上：取消不覆蓋", sp.editor.toPlainText() == before, sp.editor.toPlainText()[:20])
        sp.open_dialog()
        add("未存檔開啟：取消不開對話框", not opened["called"], opened)
        w.close()                                     # closeEvent 應詢問並被取消
        add("未存檔關閉：取消不關窗", w.isVisible(), w.isVisible())
        QMessageBox.question = lambda *a, **k: QMessageBox.Yes
        sp.paste_clipboard()
        add("未存檔貼上：同意才覆蓋", sp.editor.toPlainText() != before and sp.script is not None,
            sp.status.text()[-30:])
    finally:
        QMessageBox.question = orig_question
        QFileDialog.getOpenFileName = orig_open
    sp.load_file(EXAMPLES / "第一天上班.yaml")
    w.tabs.setCurrentIndex(1)
    QTimer.singleShot(500, guard(step2))


def step2():
    p = w.characters_page
    add("角色列數", p.table.rowCount() == 3, p.table.rowCount())
    w.grab().save(str(out / "3_characters.png"))
    QMessageBox.information = lambda *a, **k: None
    QMessageBox.warning = lambda *a, **k: None
    # 空素材不可套用（P1-7）
    before = w.script_page.editor.toPlainText()
    p.table.cellWidget(0, 2).setText("")
    p.apply()
    add("空素材會被阻擋", w.script_page.editor.toPlainText() == before, "")
    p.table.cellWidget(0, 2).setText("doomer")
    # 改顯示名稱後套用，確認劇情頁更新
    p.table.cellWidget(0, 1).setText("菜鳥")
    p.apply()
    s = w.script_page.script
    add("套用到劇情", s is not None and s.characters["doomer"].name == "菜鳥",
        s.characters["doomer"].name if s else None)
    # 試聽（真的呼叫 edge-tts）
    p.preview_voice(1)
    w.tabs.setCurrentIndex(2)
    QTimer.singleShot(300, guard(step_lib))


def step_lib():
    lp = w.library_page
    lp.keyword.setText("chad")
    lp.search()
    n_chad = lp.grid.count()
    add("素材搜尋 chad", n_chad > 0, n_chad)
    lp.keyword.setText("")
    lp.emotion.setCurrentIndex(lp.emotion.findData("cry"))
    n_cry = lp.grid.count()
    ok = n_cry > 0 and all(lp.lib.get(lp.grid.item(i).data(0x0100)).emotion == "cry" for i in range(n_cry))
    add("表情篩選 cry", ok, n_cry)
    lp.grid.setCurrentRow(0)
    w.grab().save(str(out / "4_library.png"))

    # 現場產生白底測試圖（P2-5），再背景匯入＋去背（P1-3）
    src = out / "white_bg.jpg"
    make_white_image(src)
    progress = []
    worker = lp.import_files([str(src)], "smoketest", "smile", "gui smoke", "white")
    add("匯入在背景執行緒", isinstance(worker, QThread) and lp._import_dialog is not None, type(worker).__name__)
    worker.progress.connect(lambda a, _b: progress.append(a))
    QTimer.singleShot(100, guard(lambda: wait_import(progress, 0)))


def wait_import(progress, n):
    lp = w.library_page
    if lp.import_worker is not None and n < 100:
        QTimer.singleShot(100, guard(lambda: wait_import(progress, n + 1)))
        return
    add("匯入有進度且完成", progress and progress[-1] == 1, progress)
    lp.emotion.setCurrentIndex(0)
    lp.keyword.setText("smoketest")
    lp.search()
    found = lp.grid.count()
    lp.grid.setCurrentRow(0)
    w.grab().save(str(out / "5_library_import.png"))
    a = lp.selected()
    add("匯入＋去背", found == 1 and a is not None and a.has_alpha, found)
    # 手動標表情（下拉選單＋儲存）
    lp.ed_emotion.setCurrentText("angry")
    lp.save_selected()
    lp.grid.setCurrentRow(0)
    a = lp.selected()
    add("修改表情", a is not None and a.emotion == "angry", a.emotion if a else None)
    lp.set_character_default()
    d = lp.lib.character_default("smoketest")
    add("設為角色預設圖", d is not None and d.id == a.id, (a.id, d.id if d else None))
    lp.lib.remove(a.id, delete_file=True)
    lp.search()
    add("移除（含清除預設圖）", lp.grid.count() == 0 and not a.path(lp.lib.root).exists()
        and lp.lib.character_default("smoketest") is None, lp.grid.count())
    lp.keyword.setText("")
    lp.search()
    QTimer.singleShot(7000, guard(step3))


def step3():
    p = w.characters_page
    st = p.play_status.text()
    add("試聽", st.startswith("播放中"), st[:80])
    add("試聽工作已清理", len(p._jobs) == 0, len(p._jobs))

    # 預覽頁：字幕設定要與輸出頁同步（P1-5）
    w.tabs.setCurrentIndex(3)
    pp = w.preview_page
    add("預覽列表", pp.list.count() == 9, pp.list.count())
    pp.list.setCurrentRow(2)
    off = pp.render_row(2).toImage()
    off.save(str(out / "6_preview_off.png"))
    w.output_page.burn_subtitles.setChecked(True)
    add("預覽字幕設定同步", pp.burn_subtitles, pp.burn_subtitles)
    on = pp.render_row(2).toImage()
    on.save(str(out / "6_preview_on.png"))
    w.output_page.burn_subtitles.setChecked(False)
    img_off = Image.open(out / "6_preview_off.png").convert("RGB")
    img_on = Image.open(out / "6_preview_on.png").convert("RGB")
    y0 = int(img_off.height * 0.78)
    diff = ImageChops.difference(img_off.crop((0, y0, img_off.width, img_off.height)),
                                 img_on.crop((0, y0, img_on.width, img_on.height))).convert("L")
    mean = sum(diff.histogram()[i] * i for i in range(256)) / (img_off.width * (img_off.height - y0))
    add("開啟字幕會改變預覽底部", pp.burn_subtitles is False and mean > 5, f"平均差異 {mean:.2f}")

    pp.list.setCurrentRow(2)
    ok = 2 in pp.cache and not pp.cache[2].isNull() and pp.cache[2].width() == 1920
    pp.regenerate_current()
    add("預覽＋重新產生", ok and 2 in pp.cache, pp.caption.text()[:60])

    # 預覽快取上限（避免長劇本把幾十張 1920x1080 都留在記憶體）
    lines = "\n".join(f"      - {{who: a, emotion: neutral, text: 第{i}句}}" for i in range(40))
    script40 = load_script_text("title: 快取\ncharacters:\n  a: {asset: wojak}\nscenes:\n"
                                "  - type: dialog\n    lines:\n" + lines + "\n")
    pp2 = PreviewPage(lambda: SimpleNamespace(report={}), lambda: None)
    pp2.set_script(script40)
    pp2.render_row = lambda row: QPixmap(8, 8)
    for r in range(40):
        pp2.show_row(r)
    add("預覽快取上限", len(pp2.cache) == pp2.CACHE_LIMIT and 0 not in pp2.cache
        and 39 in pp2.cache, len(pp2.cache))
    pp2.deleteLater()
    QTimer.singleShot(300, guard(step_preview_shot))


def step_preview_shot():
    w.grab().save(str(out / "6_preview.png"))
    # 空輸出路徑不可啟動（P1-4）
    op = w.output_page
    prev_worker = op.worker
    QMessageBox.warning = lambda *a, **k: None
    op.out_dir.setText("   ")
    op.start()
    add("空路徑不會啟動算圖", op.worker is prev_worker and "請先選擇" in op.status.text(), op.status.text()[:40])
    w.tabs.setCurrentIndex(4)
    op.out_dir.setText(str(ROOT / "tmp" / "gui_render"))
    op.start()
    add("背景執行緒啟動", op.worker.isRunning(), "")
    QTimer.singleShot(1500, guard(lambda: (w.grab().save(str(out / "7_output_running.png")), wait_output(0))))


def wait_output(n):
    op = w.output_page
    if op.worker.isRunning() and n < 240:
        QTimer.singleShot(500, guard(lambda: wait_output(n + 1)))
        return
    w.grab().save(str(out / "8_output_done.png"))
    mp4 = op.last_mp4
    import subprocess
    from wojak.tts import ffmpeg_exe
    info = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", mp4 or "none"], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stderr if mp4 else ""
    dur = [ln.strip() for ln in info.splitlines() if "Duration" in ln]
    add("縮圖＋上傳文字", op.thumb.pixmap() is not None and not op.thumb.pixmap().isNull()
        and "【標籤】" in op.upload.toPlainText(), op.upload.toPlainText()[:20])
    add("輸出 MP4", bool(mp4) and Path(mp4).exists() and op.bar.value() == op.bar.maximum(),
        (mp4, dur[:1], f"進度 {op.bar.value()}/{op.bar.maximum()}"))
    QTimer.singleShot(200, guard(step_cancel))


def step_cancel():
    op = w.output_page
    folder = ROOT / "tmp" / "gui_cancel"
    other = ROOT / "tmp" / "gui_cancel_other"
    shutil.rmtree(folder, ignore_errors=True)
    shutil.rmtree(other, ignore_errors=True)
    op.out_dir.setText(str(folder))
    op.start()
    add("取消按鈕可用", op.btn_cancel.isEnabled(), "")
    QTimer.singleShot(600, guard(lambda: do_cancel(op, folder, other, time.time())))


def do_cancel(op, folder, other, t0):
    op.out_dir.setText(str(other))     # 模擬使用者在算圖中改了輸出路徑
    op.cancel()

    def poll(n=0):
        if op.worker and op.worker.isRunning() and n < 100:
            QTimer.singleShot(100, guard(lambda: poll(n + 1)))
            return
        elapsed = time.time() - t0
        add("取消數秒內停止", elapsed < 10 and "取消" in op.status.text(), f"{elapsed:.2f}s")
        add("取消清理用實際算圖資料夾",
            not list(folder.glob("*.mp4")) and not (folder / "frames").exists() and not other.exists(),
            f"{folder} / {other}")
        finish()
    poll()


def finish():
    for r in results:
        print(("通過" if r[1] else "失敗"), r[0], r[2], flush=True)
    # 測試過程中改過劇情（dirty），關窗會跳未存檔提醒；自動測試直接選「是」。
    QMessageBox.question = lambda *a, **k: QMessageBox.Yes
    app.quit()


QTimer.singleShot(800, guard(step1))
app.exec()
sys.exit(0 if all(r[1] for r in results) else 1)
