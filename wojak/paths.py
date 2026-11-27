"""所有資料夾位置集中在這裡。

- 開發時：專案根目錄（wojak 套件的上一層）
- 打包成 exe 後：exe 所在的資料夾（素材庫、快取、輸出都放在 exe 旁邊）
- 環境變數 WOJAK_HOME 可以指定其他位置（例如讓 exe 共用開發用的素材庫）
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

_INVALID_FILENAME = re.compile(r'[\\/:*?"<>|\s]+')


def safe_slug(name: str, fallback: str = "未命名") -> str:
    """把標題變成安全的檔名／資料夾名；空白與 Windows 保留字元換成底線。"""
    slug = _INVALID_FILENAME.sub("_", str(name)).strip("_")
    return slug or fallback

FROZEN = getattr(sys, "frozen", False)
if os.environ.get("WOJAK_HOME"):
    APP_DIR = Path(os.environ["WOJAK_HOME"]).resolve()
elif FROZEN:
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent.parent

# 隨程式附帶的唯讀資料（範例劇情）：打包後在 _internal 裡
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))

LIBRARY_DIR = APP_DIR / "assets" / "library"
CACHE_DIR = APP_DIR / "assets" / "cache"
OUTPUT_DIR = APP_DIR / "output"
EXAMPLES_DIR = BUNDLE_DIR / "examples"
