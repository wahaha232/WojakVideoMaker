"""打包入口：PyInstaller 用這個檔案產生 WojakVideoMaker.exe。"""
import sys

from wojak.gui.main_window import run

if __name__ == "__main__":
    sys.exit(run())
