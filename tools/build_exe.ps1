# 打包 WOJAK 影片產生器（onedir，輸出在 dist\WojakVideoMaker）
# 用法：powershell -ExecutionPolicy Bypass -File tools\build_exe.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
.\.venv\Scripts\pyinstaller --noconfirm --log-level WARN WojakVideoMaker.spec
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
# 驗證：真的開啟介面並算出範例 MP4，結果在 tmp\exe_selftest\selftest.json
$out = Join-Path (Join-Path (Get-Location) 'tmp') 'exe_selftest'
$env:WOJAK_HOME = (Get-Location).Path
Start-Process -Wait '.\dist\WojakVideoMaker\WojakVideoMaker.exe' -ArgumentList '--selftest', "`"$out`""
Get-Content (Join-Path $out 'selftest.json') -Encoding UTF8
