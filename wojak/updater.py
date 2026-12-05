"""雲端自動更新：透過 GitHub Releases 檢查新版、下載、驗證 SHA256 並套用更新。

更新時會保留使用者的 assets/ 與 output/ 資料夾，只替換程式檔案。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import __version__, paths, proc

DEFAULT_REPO = os.environ.get("WOJAK_UPDATE_REPO", "wahaha232/WojakVideoMaker")
API_BASE = "https://api.github.com"


@dataclass(frozen=True)
class ReleaseInfo:
    version: str
    tag: str
    name: str
    notes: str
    html_url: str
    asset_name: str
    download_url: str
    asset_size: int
    sha256_url: str = ""
    api_asset_url: str = ""


def parse_version(text: str) -> tuple[int, ...]:
    """把 'v0.3.0' 或 '0.3.0-beta' 轉成可比較的整數 tuple。"""
    nums = [int(n) for n in re.findall(r"\d+", str(text or ""))]
    return tuple(nums) if nums else (0,)


def is_newer(remote_version: str, current_version: str = __version__) -> bool:
    return parse_version(remote_version) > parse_version(current_version)


def _resolve_token(token: str | None = None) -> str:
    if token:
        return token.strip()
    for env_key in ("WOJAK_UPDATE_TOKEN", "GITHUB_TOKEN", "GH_TOKEN"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
    # 若本機已登入 gh CLI（例如 private repo 開發機），嘗試取得 token
    try:
        r = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True,
                           timeout=3, **proc.no_window_kwargs())
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except Exception:
        pass
    return ""


def _github_headers(token: str = "", accept: str = "application/vnd.github+json") -> dict[str, str]:
    h = {
        "Accept": accept,
        "User-Agent": f"WojakVideoMaker/{__version__}",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def check_update(current_version: str = __version__, repo: str = DEFAULT_REPO,
                 token: str | None = None, timeout: int = 12) -> tuple[bool, ReleaseInfo | None]:
    """檢查 GitHub 最新 Release。回傳 (是否有新版, ReleaseInfo 或 None)。"""
    tok = _resolve_token(token)
    url = f"{API_BASE}/repos/{repo}/releases/latest"
    req = urllib.request.Request(url, headers=_github_headers(tok))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return False, None
        raise RuntimeError(f"檢查更新失敗（HTTP {e.code}）：{e.reason}") from e
    except Exception as e:
        raise RuntimeError(f"無法連線到更新伺服器：{e}") from e

    tag = str(data.get("tag_name") or "").strip()
    version = tag.lstrip("vV") or str(data.get("name") or "").strip()
    assets = data.get("assets") or []
    zip_asset = None
    sha_asset = None
    for a in assets:
        name = str(a.get("name") or "")
        low = name.lower()
        if low.endswith(".zip") and zip_asset is None:
            zip_asset = a
        elif "sha256" in low and sha_asset is None:
            sha_asset = a

    info = ReleaseInfo(
        version=version,
        tag=tag,
        name=str(data.get("name") or tag),
        notes=str(data.get("body") or "").strip(),
        html_url=str(data.get("html_url") or ""),
        asset_name=str(zip_asset.get("name") or "") if zip_asset else "",
        download_url=str(zip_asset.get("browser_download_url") or "") if zip_asset else "",
        asset_size=int(zip_asset.get("size") or 0) if zip_asset else 0,
        sha256_url=str(sha_asset.get("url") or sha_asset.get("browser_download_url") or "") if sha_asset else "",
        api_asset_url=str(zip_asset.get("url") or "") if zip_asset else "",
    )
    return is_newer(info.version, current_version), info


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def _fetch_expected_sha256(info: ReleaseInfo, token: str, timeout: int = 12) -> str | None:
    if not info.sha256_url:
        return None
    accept = "application/octet-stream" if "/releases/assets/" in info.sha256_url else "*/*"
    req = urllib.request.Request(info.sha256_url, headers=_github_headers(token, accept=accept))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            text = resp.read().decode("utf-8", errors="ignore")
    except Exception:
        return None
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            fname = parts[-1].lstrip("*")
            if not info.asset_name or fname.lower() == info.asset_name.lower():
                return parts[0].lower()
    m = re.search(r"\b([0-9a-fA-F]{64})\b", text)
    return m.group(1).lower() if m else None


def download_update(info: ReleaseInfo, dest_dir: Path | None = None,
                    token: str | None = None,
                    progress: Callable[[int, int], None] | None = None,
                    cancel_event=None, timeout: int = 60) -> Path:
    """下載更新壓縮檔並驗證完整性（若有 SHA256SUMS）。"""
    if not info.download_url and not info.api_asset_url:
        raise RuntimeError("這個版本沒有附帶 Windows 更新壓縮檔")
    tok = _resolve_token(token)
    out_dir = Path(dest_dir) if dest_dir else (paths.CACHE_DIR / "updates")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / (info.asset_name or f"WojakVideoMaker-{info.version}.zip")
    tmp = target.with_suffix(".part")

    # 私人 repo 需要透過 GitHub API asset URL + octet-stream 下載
    url = info.api_asset_url if (tok and info.api_asset_url) else info.download_url
    accept = "application/octet-stream" if (tok and info.api_asset_url) else "*/*"
    req = urllib.request.Request(url, headers=_github_headers(tok, accept=accept))

    total = info.asset_size
    done = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(tmp, "wb") as out:
            if not total:
                total = int(resp.headers.get("Content-Length") or 0)
            while True:
                if cancel_event is not None and cancel_event.is_set():
                    raise RuntimeError("已取消下載更新")
                chunk = resp.read(1 << 16)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
        if info.asset_size and done != info.asset_size:
            raise RuntimeError(f"下載大小不符：預期 {info.asset_size} bytes，實際 {done} bytes")
        expected = _fetch_expected_sha256(info, tok)
        if expected:
            actual = _sha256_file(tmp)
            if actual != expected:
                raise RuntimeError(f"更新檔 SHA256 驗證失敗（預期 {expected[:12]}，實際 {actual[:12]}）")
        if not zipfile.is_zipfile(tmp):
            raise RuntimeError("下載的檔案不是有效的 ZIP 壓縮檔")
        os.replace(tmp, target)
        return target
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def extract_update(zip_path: Path, stage_dir: Path) -> Path:
    """解壓更新檔到暫存資料夾，回傳包含 WojakVideoMaker.exe 的根目錄。"""
    if stage_dir.exists():
        shutil.rmtree(stage_dir, ignore_errors=True)
    stage_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(stage_dir)
    # 若 zip 內多包了一層 WojakVideoMaker/，自動往下找
    if (stage_dir / "WojakVideoMaker.exe").exists():
        return stage_dir
    for sub in stage_dir.iterdir():
        if sub.is_dir() and (sub / "WojakVideoMaker.exe").exists():
            return sub
    return stage_dir


def launch_updater(zip_path: Path, app_dir: Path | None = None,
                   exe_name: str = "WojakVideoMaker.exe") -> Path:
    """解壓更新檔並啟動背景 PowerShell 腳本：等主程式結束後覆蓋更新並重啟（保留 assets/ 與 output/）。"""
    target_dir = Path(app_dir or paths.APP_DIR).resolve()
    stage_root = paths.CACHE_DIR / "updates" / "staging"
    src_dir = extract_update(zip_path, stage_root)

    script_path = paths.CACHE_DIR / "updates" / "apply_update.ps1"
    pid = os.getpid()
    ps = f"""$ErrorActionPreference = 'Stop'
$pidToWait = {pid}
for ($i = 0; $i -lt 60; $i++) {{
    if (-not (Get-Process -Id $pidToWait -ErrorAction SilentlyContinue)) {{ break }}
    Start-Sleep -Milliseconds 500
}}
$src = '{str(src_dir).replace("'", "''")}'
$dst = '{str(target_dir).replace("'", "''")}'
Get-ChildItem -LiteralPath $src -Force | ForEach-Object {{
    if ($_.Name -in @('assets', 'output')) {{ return }}
    $destPath = Join-Path $dst $_.Name
    if ($_.PSIsContainer) {{
        if (Test-Path -LiteralPath $destPath) {{
            Remove-Item -LiteralPath $destPath -Recurse -Force
        }}
        Copy-Item -LiteralPath $_.FullName -Destination $destPath -Recurse -Force
    }} else {{
        Copy-Item -LiteralPath $_.FullName -Destination $destPath -Force
    }}
}}
$exe = Join-Path $dst '{exe_name}'
if (Test-Path -LiteralPath $exe) {{
    Start-Process -FilePath $exe -WorkingDirectory $dst
}}
"""
    script_path.write_text(ps, encoding="utf-8")
    if sys.platform == "win32":
        subprocess.Popen(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path)],
            **proc.no_window_kwargs(),
        )
    return script_path
