"""子行程共用設定。

打包版是 windowed（console=False），呼叫 FFmpeg 等命令列程式時如果沒有指定
CREATE_NO_WINDOW，Windows 會替每個子行程開一個黑色命令視窗。這裡集中處理，
避免每處呼叫都要自己判斷平台。
"""
from __future__ import annotations

import subprocess
import sys


def no_window_kwargs() -> dict:
    """Windows 上回傳 creationflags=CREATE_NO_WINDOW，其他平台回傳空 dict。"""
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}
