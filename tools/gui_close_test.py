r"""驗證「算圖中關閉視窗」不會卡住，也不會用 QThread.terminate() 強殺執行緒。

用法：.venv\Scripts\python tools\gui_close_test.py
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from wojak.gui.main_window import MainWindow  # noqa: E402

out = ROOT / "tmp" / "close_test"
app = QApplication(sys.argv)
w = MainWindow()
w.show()
w.script_page.load_file(ROOT / "examples" / "第一天上班.yaml")
w.output_page.out_dir.setText(str(out))
w.output_page.start()
if not (w.output_page.worker and w.output_page.worker.isRunning()):
    print("算圖沒有啟動")
    sys.exit(2)

QMessageBox.question = lambda *a, **k: QMessageBox.Yes
result = {}


def close_now():
    t = time.time()
    w.close()
    result["close_seconds"] = time.time() - t
    result["closed"] = not w.isVisible()


def give_up():
    if "close_seconds" not in result:
        print("關窗超過 15 秒仍未完成")
        app.exit(2)


QTimer.singleShot(900, close_now)
QTimer.singleShot(15000, give_up)
code = app.exec()
sec = result.get("close_seconds", 999)
ok = sec < 10 and result.get("closed") and code == 0
print(f"close_seconds={sec:.2f} closed={result.get('closed')} exit={code}")
print(f"pass={ok}")
sys.exit(0 if ok else 1)
