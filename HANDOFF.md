# 交接事項（2026-11-27 13:55）

- 專案：`D:\Claude\WojakVideoMaker`
- 分支：`master`
- 最新 commit：`89caf1e`（交接文件另有一筆提交，請以 `git log -1` 為準）
- GitHub：https://github.com/wahaha232/WojakVideoMaker（private）
- 目前狀態：**P0～P2 全部完成並驗證**；沒有已知的程式修正待辦。**這台電腦不下載素材**，家裡 PC 先測試，經使用者同意再下載。

## 下載政策（2026-11-27）

- **這台電腦**：不下載素材或模型；保留現有 `assets/library`（117 MB）。
- **家裡 PC**：先測試；經使用者明確同意後才執行 `setup`／`dataset download`／`model download`。
- 素材同意範圍 22 個分類，預設不限總量（全部約 **1,378.6 MB**）；rembg u2net 模型約 176 MB。
- `dataset plan` 只抓檔清單，不會下載圖片。

## 已完成（含驗證）

| 項目 | 狀態 | 驗證 |
|---|---|---|
| P0-1 打包腳本路徑／改用 `.spec` | 完成 | `tools\build_exe.ps1` 實際打包＋selftest 通過 |
| P0-2 Windows subprocess 不閃黑窗 | 完成 | `proc.py`＋`CREATE_NO_WINDOW`；exe 算圖正常 |
| P0-3 `frames.txt` 單引號跳脫 | 完成 | 含單引號路徑實際算出 MP4 |
| P0-4 resolver 快取／`Image.open` 用 `with` | 完成 | 弱引用回收、檔案可刪除測試 |
| P1-1 TTS 原子寫入＋同句鎖 | 完成 | 併發測試；原電腦補上 `os.replace` 重試 |
| P1-2 白底去背獨立遮罩 | 完成 | 洋紅、黑框內白色保留 |
| P1-3 匯入背景執行緒＋進度 | 完成 | gui_smoke 實際背景匯入；AI 模型未下載 |
| P1-4 算圖取消／關窗／空路徑 | 完成 | 取消與關窗快速停止、無半成品 |
| P1-5 預覽同步底部字幕設定 | 完成 | 預覽與輸出底部差異符合設定 |
| P1-6 未存檔提醒 | 完成 | 開啟／貼上／關閉攔截測試 |
| P1-7 試聽 job 清理／空素材阻擋 | 完成 | gui_smoke 驗證 |
| P2-1 背景漸層快取 | 完成 | 單元測試與渲染時間下降 |
| P2-2 不重複存 frame／重算清舊 frames | 完成 | 每句一張、重算不殘留 |
| P2-3 `list_characters`／`RETURNING id`／合併 UPDATE | 完成 | 單元測試、GUI 不再直接查 DB |
| P2-4 TTS 有限並行（最多 3 句） | 完成 | 並行上限與取消測試 |
| P2-5 gui_smoke 現場產測試圖 | 完成 | 不依賴 `tmp/cut` |
| P2-6 補 cutout／compose／placeholder／render 測試 | 完成 | 單元 **40 個通過（1 skip）** |
| P2-7 selftest 參數／過時註解／重複檢查 | 完成 | exe 缺參數 4 秒內 Exit 2；不再開介面卡住 |

13:55 前回歸：

- 單元測試：**40 個通過（1 skip）**
- `tools\gui_smoke.py`：**31 項通過**
- `tools\gui_flow_test.py`：**10 項通過**（7.97 秒 MP4）
- 打包：`dist\WojakVideoMaker` **490.8 MB**
- exe `--selftest`：**Exit Code 0**（32.08 秒 MP4、977,198 bytes）
- exe 缺 `--selftest` 參數：**Exit Code 2，4 秒內結束**

GitHub 全新 clone 驗證（2026-11-27 13:40）：

- 從 GitHub clone 到空資料夾，單元測試 **40 個通過（1 skip）**。
- `python -m wojak --help` 正常。
- 卡片劇情實際算出 **0.50 秒 MP4**，不需要本地 `assets` 或模型。
- `dataset plan` 實測 **6,448 張、1,378.6 MB（無上限）**；只抓清單，沒有下載。
- 新電腦 clone 後先用暫用圖測試；經使用者同意再執行 `setup` 下載。

18:00～18:21 再回歸（2026-11-27）：

- 單元測試：**41 個通過（1 skip）**（新增 dataset.plan 無上限測試）。
- `gui_smoke`：**31 項通過**（兩個情境）；`gui_flow_test`：**10 項通過**。
- 重新打包後 exe `--selftest`：**Exit Code 0**（32.08 秒 MP4、978,295 bytes）；缺參數 **Exit 2**。
- `dataset plan` 無上限：6,448 張、1,378.6 MB；`--limit-mb 100`：512 張、96.7 MB（只看計畫，無下載）。
- 再次清理 `tmp`、`build`、`assets/cache`，約省 66.4 MB；保留 `dist`、`assets/library`、`output`。

## 待完成／未驗證

程式修正：**無**。

只剩驗證與使用者事項：

1. **AI 去背（rembg）**：已加下載指令 `python -m wojak model download`；原電腦模型已存在，但 AI 去背路徑仍沒有用真實照片實測。
2. **素材庫**：`assets/library` 不在 git；**這台電腦不下載素材**。家裡 PC 先測試，經使用者明確同意後再下載（22 分類、預設不限總量，全部約 1,378 MB）。
3. **實機試聽／試用**：自動測試聽不到聲音，請使用者開 exe 實際看影片、聽配音。
4. **政治／國旗變體**：請使用者在素材庫手動隱藏。

## 18:00～18:55 接續（原電腦）

1. 先 `git pull origin master`，讀 `HANDOFF.md`、`PROGRESS.md`、`BUGFIX_清單_2026-11-27.md`。
2. **不要下載素材或模型**：不執行 `setup`／`dataset download`／`model download`；這台電腦保留現有 `assets/library`。
3. 再跑一次完整回歸（單元、gui_smoke、gui_flow、exe selftest）。
4. 若發現殘留問題，照 Bug 清單規則修正、驗證、commit（訊息開頭寫編號）。
5. **18:55 前**停止新項目，更新本文件與 PROGRESS，commit、push、發 Telegram。
6. 19:00 後由家裡 PC 接手，不再修改。

## 19:00 家裡 PC 接手

1. `git pull origin master`（private repo 需先登入 GitHub）。
2. 讀 `HANDOFF.md`、`PROGRESS.md`、`BUGFIX_清單_2026-11-27.md`。
3. 安裝環境：`py -3.12 -m venv .venv`、`.\.venv\Scripts\python -m pip install -r requirements.txt`。
4. **先不要下載素材或模型（2026-11-27 使用者指示）**。缺少素材時先用暫用圖；等使用者在家裡測試後明確同意，才執行：
   ```powershell
   .\.venv\Scripts\python -m wojak setup

   # 只下載素材（同意範圍：22 分類、預設不限總量，全部約 1,378 MB）
   .\.venv\Scripts\python -m wojak dataset download

   # 只下載 rembg u2net 模型（約 176 MB）
   .\.venv\Scripts\python -m wojak model download
   ```
   模型會放在 `%USERPROFILE%\.rembg\models`。不要自動執行這些指令。
5. 驗證指令：
   ```powershell
   .\.venv\Scripts\python -m unittest discover -s tests -t .
   .\.venv\Scripts\python tools\gui_smoke.py
   .\.venv\Scripts\python tools\gui_flow_test.py
   $env:WOJAK_HOME="D:\Claude\WojakVideoMaker"
   .\dist\WojakVideoMaker\WojakVideoMaker.exe --selftest "D:\Claude\WojakVideoMaker\tmp\exe_selftest"
   ```
6. 有問題先查 `PROGRESS.md` 的每日紀錄與 `BUGFIX_清單`，不要重做已完成項目。

## 注意

- `.venv`、`assets/library`、`assets/cache`、`output`、`tmp`、`dist`、`build` 不在 git。
- 本機已清除 `tmp`、`build`、`assets/cache`、`__pycache__`、`.kilo.lock` 與程式碼彙整 txt；保留 `.venv`、`assets/library`、`dist`、`output`。
- 兩台電腦不要同時修改；動工前先 `git pull`，收工 commit 後再 push。
- Telegram 報告腳本：`D:\Claude\TELGRAM REPORT\send_report.ps1`（原電腦可用；家裡若沒有就只更新 git）。


## 2026-11-27 22:25 家用電腦接手完成（G:）

- 家用電腦依使用者指示，將整個專案搬到 **`G:\WojakVideoMaker`**；原 `D:\Claude\WojakVideoMaker` 已不存在。
- 以 `G:\Python312\python.exe`（3.12.10、SQLite 3.49.1）重建 `.venv`；`pip`／`pyinstaller` 啟動器正常。
- 依目前預設（不限總量）下載同意範圍 22 分類：**6,448 張、1,378.6 MB、失敗 0**，Pillow 逐張驗證 0 失敗；素材只在 `G:\WojakVideoMaker\assets\library`，C/D/E/F 沒有素材。
- 以 3.12 重新打包 `dist\WojakVideoMaker`（488.8 MB）並通過 selftest（32.08 秒 MP4、1,100,819 bytes）；回歸：單元 41、gui_smoke 31、gui_flow 10。
- 未下載 rembg u2net 模型（AI 去背未實測）；模型若下載會放在 `%USERPROFILE%\.rembg\models`（C:），不是素材。
- 注意：本文件前面寫的 `D:\Claude\...` 指令是公司電腦路徑；家用電腦請改成 `G:\WojakVideoMaker`。
