r"""完整流程整合測試（D8）：只透過介面操作，從貼上劇情到算出 MP4。
用法：.venv\Scripts\python tools\gui_flow_test.py
1. 劇情頁貼上新劇情（含格式錯誤 → 修正）
2. 角色設定頁：把 a 角色指定成素材庫固定一張（#編號），改聲音，套用
3. 預覽頁：逐格預覽，確認 a 角色用的是指定素材
4. 輸出頁：背景算圖，確認 MP4 長度、影格內容（指定素材有出現）
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageChops  # noqa: E402
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from wojak.gui.main_window import MainWindow  # noqa: E402
from wojak.gui.output_page import OutputPage  # noqa: E402
from wojak.library import Library  # noqa: E402
from wojak.tts import ffmpeg_exe  # noqa: E402
from wojak import compose  # noqa: E402

QMessageBox.information = lambda *a, **k: None
out = ROOT / "tmp" / "flow"
out.mkdir(parents=True, exist_ok=True)

BAD = """title: 加班之夜
characters:
  a: { asset: wojak, voice: zh-TW-HsiaoChenNeural, name: 小美 }
  b: { asset: npc, name: 同事 }
scenes:
  - type: card
    text: 晚上十點
  - type: dialog
    background: office
    lines:
      - { who: a, emotion: sleepy, text: 今天又要加班了。 }
      - { who: b, emotion: neutral, text: 習慣就好。 }
"""
GOOD = BAD.replace("emotion: sleepy", "emotion: tired")

with Library() as lib:
    pick = lib.query(character="wojak", emotion="cry", limit=5)[-1]   # 故意選一張「cry」當固定素材
PICK_ID = pick.id
results = []
ORIG_BURN = False
app = QApplication(sys.argv)
w = MainWindow()
w.show()


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))


def guard(fn):
    def wrapped(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception:
            import traceback
            traceback.print_exc()
            app.exit(2)
    return wrapped


def s1():
    sp = w.script_page
    sp.editor.setPlainText(BAD)       # 模擬貼上
    sp.check()
    check("貼上錯誤劇情會報錯", sp.script is None and sp.errors.count() == 1, sp.errors.item(0).text() if sp.errors.count() else "")
    sp.editor.setPlainText(GOOD)
    sp.check()
    check("修正後通過", sp.script is not None, sp.status.text()[-40:])
    w.tabs.setCurrentIndex(1)
    QTimer.singleShot(300, guard(s2))


def s2():
    cp = w.characters_page
    cp.table.cellWidget(0, 2).setText(f"#{PICK_ID}")
    cp.table.cellWidget(0, 2).editingFinished.emit()
    cb = cp.table.cellWidget(1, 3)
    cb.setCurrentIndex(cb.findData("zh-CN-YunjianNeural"))
    w.grab().save(str(out / "1_characters.png"))
    cp.apply()
    s = w.script_page.script
    check("套用：素材與聲音", s and s.characters["a"].asset == f"#{PICK_ID}" and s.characters["b"].voice == "zh-CN-YunjianNeural",
          (s.characters["a"].asset, s.characters["b"].voice) if s else None)
    w.tabs.setCurrentIndex(3)
    QTimer.singleShot(300, guard(s3))


def s3():
    pp = w.preview_page
    pp.list.setCurrentRow(1)
    cap = pp.caption.text()
    check("預覽用指定素材", f"#{PICK_ID} " in cap, cap)
    w.grab().save(str(out / "2_preview.png"))
    w.tabs.setCurrentIndex(4)
    op = w.output_page
    global ORIG_BURN
    ORIG_BURN = op.burn_subtitles.isChecked()
    # 設定要能記住：開 → 關，新建的輸出頁應讀到最新值
    op.burn_subtitles.setChecked(True)
    probe = OutputPage()
    remembered = probe.burn_subtitles.isChecked()
    probe.deleteLater()
    op.burn_subtitles.setChecked(False)
    check("字幕設定會記住且可關閉", remembered and not op.burn_subtitles.isChecked(), remembered)
    op.out_dir.setText(str(out / "render"))
    op.start()
    QTimer.singleShot(500, guard(lambda: wait(0)))


def wait(n):
    op = w.output_page
    if op.worker.isRunning() and n < 300:
        QTimer.singleShot(500, guard(lambda: wait(n + 1)))
        return
    w.grab().save(str(out / "3_output.png"))
    mp4 = op.last_mp4
    check("算出 MP4", mp4 and Path(mp4).exists(), op.status.text()[-80:])
    if mp4:
        info = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", mp4], capture_output=True, text=True,
                              encoding="utf-8", errors="replace").stderr
        dur = [ln.strip() for ln in info.splitlines() if "Duration" in ln or "Stream" in ln]
        check("影音串流", len(dur) == 3 and "1920x1080" in info and "Audio" in info, dur)
        # 從影片抓第一句的畫面，和預覽圖比對（同一張素材 → 畫面幾乎相同）
        frame = out / "frame_line1.png"
        subprocess.run([ffmpeg_exe(), "-loglevel", "error", "-y", "-ss", "3.5", "-i", mp4, "-frames:v", "1", str(frame)])
        rendered = Image.open(frame).convert("RGB")
        expected = Image.open(sorted((out / "render" / "frames").glob("scene02_line01*.png"))[0]).convert("RGB")
        diff = ImageChops.difference(rendered, expected).convert("L")
        mean = sum(diff.histogram()[i] * i for i in range(256)) / (rendered.width * rendered.height)
        check("影片畫面＝指定素材的畫面", mean < 3, f"平均差異 {mean:.2f}")
        # 底部字幕關閉：比對畫面底部和「只有對話框、沒有底部字幕」的原圖
        base = compose.render_dialog_line(w.script_page.script, w.script_page.script.scenes[1], 0)
        y0 = int(base.height * 0.78)
        crop_base = base.crop((0, y0, base.width, base.height)).convert("RGB")
        crop_mp4 = rendered.crop((0, y0, rendered.width, rendered.height)).convert("RGB")
        bdiff = ImageChops.difference(crop_base, crop_mp4).convert("L")
        bmean = sum(bdiff.histogram()[i] * i for i in range(256)) / (crop_base.width * crop_base.height)
        check("底部沒有重複字幕", bmean < 8, f"底部平均差異 {bmean:.2f}")
        srt = out / "render" / "subtitles.srt"
        check("SRT 照常輸出", srt.exists() and "-->" in srt.read_text(encoding="utf-8"), str(srt))
    w.output_page.burn_subtitles.setChecked(ORIG_BURN)
    for r in results:
        print(("通過" if r[1] else "失敗"), r[0], r[2], flush=True)
    # 測試過程改過劇情（dirty），關窗會跳未存檔提醒；自動測試直接選「是」。
    QMessageBox.question = lambda *a, **k: QMessageBox.Yes
    app.quit()


QTimer.singleShot(800, guard(s1))
app.exec()
sys.exit(0 if results and all(r[1] for r in results) else 1)
