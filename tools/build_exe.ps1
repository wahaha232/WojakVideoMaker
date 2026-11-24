# 打包 WOJAK 影片產生器（onedir，輸出在 dist\WojakVideoMaker）
# 用法：powershell -ExecutionPolicy Bypass -File toolsuild_exe.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
.\.venv\Scripts\pyinstaller --noconfirm --windowed --name WojakVideoMaker `
    --add-data "examples;examples" --collect-all imageio_ffmpeg --collect-data edge_tts `
    --log-level WARN wojak_app.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
# 驗證：真的開啟介面並算出範例 MP4，結果在 tmpxe_selftest\selftest.json
$out = Join-Path (Get-Location) "tmpxe_selftest"
$env:WOJAK_HOME = (Get-Location).Path
Start-Process -Wait ".\dist\WojakVideoMaker\WojakVideoMaker.exe" -ArgumentList "--selftest", "`"$out`""
Get-Content (Join-Path $out "selftest.json") -Encoding UTF8
