# 打包 WOJAK 影片產生器（onedir，輸出在 dist\WojakVideoMaker）
# 用法：powershell -ExecutionPolicy Bypass -File tools\build_exe.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
.\.venv\Scripts\pyinstaller --noconfirm --log-level WARN WojakVideoMaker.spec
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# 驗證：真的開啟介面並算出範例 MP4；ExitCode 或 JSON 任一失敗就讓建置失敗
$out = Join-Path (Join-Path (Get-Location) 'tmp') 'exe_selftest'
$json = Join-Path $out 'selftest.json'
if (Test-Path $json) { Remove-Item -LiteralPath $json -Force }
$env:WOJAK_HOME = (Get-Location).Path
$p = Start-Process '.\dist\WojakVideoMaker\WojakVideoMaker.exe' `
    -ArgumentList '--selftest', "`"$out`"" -PassThru -Wait
$code = $p.ExitCode
if (-not (Test-Path $json)) {
    [Console]::Error.WriteLine("selftest 沒有產生 selftest.json（ExitCode=$code）")
    exit 1
}
$result = Get-Content -LiteralPath $json -Raw -Encoding UTF8 | ConvertFrom-Json
Get-Content -LiteralPath $json -Encoding UTF8
$ok = ($code -eq 0) -and (-not $result.error) -and $result.ok -and $result.mp4 -and
      (Test-Path -LiteralPath $result.mp4) -and ((Get-Item -LiteralPath $result.mp4).Length -gt 0)
if (-not $ok) {
    [Console]::Error.WriteLine("selftest 失敗（ExitCode=$code）")
    exit 1
}
Write-Output "selftest 通過（ExitCode=0，MP4 $($result.mp4_size) bytes）"
