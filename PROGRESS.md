# 開發進度

排程見 SCHEDULE.md，規格見 PLAN.md。

> **2026-11-26 起每日開發改由 Kilo 執行**（每天 12:00～14:00，DeepSeek 離峰），流程見 `KILO_每日開發提示詞.md`；Claude 的 09:00 排程已停用。

## 目前狀態

- 專案狀態：Bug 修正 P0～P2 **全部完成**（含原電腦補強）＋ 2026-11-27 Code Review 修正，等使用者驗收
- 已完成：規劃、排程、D1～D9、K1～K6、2026-11-27 的 P0-1～P2-7 共 18 項、README
- 下一個要做：無（18 項皆完成並驗證）。家用電腦已搬到 `G:\WojakVideoMaker`，並依目前預設下載同意範圍 22 分類 6,448 張素材（1,378.6 MB）；rembg 模型仍未下載，AI 去背未實測
- 交接文件：`HANDOFF.md`（已完成／待完成／家裡接手步驟）
- 清單：`BUGFIX_清單_2026-11-27.md`（詳細）＋下面「Kilo 工作清單」
- GitHub：https://github.com/wahaha232/WojakVideoMaker（private，主分支 `master`）
- 結案報告：`reports\結案報告_2026-11-26.md`
- 注意：exe `--selftest` 要帶輸出資料夾，例如 `.\dist\WojakVideoMaker\WojakVideoMaker.exe --selftest "D:\Claude\WojakVideoMaker\tmp\exe_selftest"`，並先設 `WOJAK_HOME=D:\Claude\WojakVideoMaker`；只寫 `--selftest` 現在會 Exit 2，不再開介面卡住（家用電腦路徑為 `G:\WojakVideoMaker`）。

## Kilo 工作清單

<!-- 使用者或 Claude 在這裡列給 Kilo 做的項目，Kilo 依序做，做完打勾 -->

**完成批次（2026-11-26，規則見 `KILO_完成批次提示詞.md`）**：已完成。

| 步驟 | 內容 | 狀態 |
|---|---|---|
| K1 | 台灣男聲 YunJhe 失敗自動改用 Yunxi 備援（待處理 1） | ✅ |
| K2 | 角色預設圖（待處理 3） | ✅ |
| K3 | 素材庫手動標表情（待處理 4） | ✅ |
| K4 | 「燒入底部字幕」設定，預設關閉（待處理 5） | ✅ |
| K5 | 回歸測試＋重新打包 exe（待處理 6：exe 大小維持現狀） | ✅ |
| K6 | D10 結案：README、結案報告、發 Telegram | ✅ |

**Bug 修正批次（2026-11-27 起）**：12:00～14:00 施工，13:50 後不開始新項目；若未完成，18:00～19:00 繼續；19:00 前仍未完成就停止新項目，更新進度、commit、push GitHub，交家裡 Kilo 接續。詳細內容見 `BUGFIX_清單_2026-11-27.md`。

| 編號 | 項目 | 優先 | 狀態 |
|---|---|---|---|
| P0-1 | `tools/build_exe.ps1` 路徑修復、改用 `.spec` 打包 | P0 | ✅ 家用電腦實跑打包＋selftest 通過|
| P0-2 | Windows subprocess 加 `CREATE_NO_WINDOW` | P0 | ✅ exe 算圖 12.8 秒、輪詢 ConsoleWindowClass 視窗 0 次|
| P0-3 | `frames.txt` 路徑跳脫單引號 | P0 | ✅ 含單引號資料夾實際算出 2.93 秒 MP4|
| P0-4 | `AssetResolver` 移除類別層級 `lru_cache`、`Image.open` 用 `with` | P0 | ✅ 單元測試（弱引用可回收、檔案可刪除）|
| P1-1 | TTS 暫存檔原子寫入，避免競態 | P1 | ✅ 兩執行緒同 key 併發測試、無 .tmp 殘留|
| P1-2 | 白底去背改用獨立遮罩，避免洋紅誤刪 | P1 | ✅ 洋紅像素保留、白底透明單元測試|
| P1-3 | rembg 匯入搬到背景執行緒＋進度 | P1 | ✅ 背景執行緒＋進度實際匯入；AI 模型未下載故未實測|
| P1-4 | 算圖取消機制、關閉不卡 60 秒、空路徑防呆 | P1 | ✅ 取消 0.11 秒停止、關窗 0.11 秒、無半成品|
| P1-5 | 預覽同步「燒入底部字幕」設定 | P1 | ✅ gui_smoke 比對底部平均差異 9.12|
| P1-6 | 接上未存檔提醒 `ask_discard()` | P1 | ✅ gui_smoke 貼上／開啟／關閉攔截測試|
| P1-7 | 試聽 job 清理、空 asset 不寫回 YAML | P1 | ✅ gui_smoke 驗證 _jobs 清空與空素材阻擋|
| P2-1 | 背景漸層快取 | P2 | ✅ 單元測試快取回傳副本、渲染時間下降|
| P2-2 | 關閉字幕時不重複存相同 PNG | P2 | ✅ 9 格 frames（7 句）＋SRT 7 段；單元測試|
| P2-3 | 封裝 `list_characters()`、`RETURNING id`、合併 UPDATE | P2 | ✅ 單元測試＋GUI 不再直接碰 lib.db|
| P2-4 | TTS 有限並行合成 | P2 | ✅ 單元測試最大同時 2～3 句；實際算圖正常|
| P2-5 | gui_smoke 現場產生測試圖 | P2 | ✅ 不再依賴 tmp/cut/white_bg.jpg|
| P2-6 | 補 cutout／compose／render 單元測試 | P2 | ✅ 單元測試 38 個通過|
| P2-7 | 零星清理（重複檢查、selftest 參數、過時註解） | P2 | ✅ 缺參數不崩潰（實跑 exe 4 秒存活）|

## 待使用者處理

> 回覆方式：直接在該項後面寫「**決定：……**」。原編號保留，方便對照舊紀錄。

2. **素材裡混有政治／國旗類變體**（👀 需要你）：同意下載的分類（例如 Crying_Wojak）裡，有國旗臉、紅星帽、徽章圖案等變體。
   已加「隱藏」功能（隱藏的不會被自動挑選），請在素材庫頁把不想用的圖隱藏。
7. **實機試用**（👀 需要你）：請開 `dist\WojakVideoMaker\WojakVideoMaker.exe` 實際操作一次，聽聽配音、看影片（自動測試聽不到聲音）。
   註：exe 旁邊沒有素材庫，會用暫用圖；要用素材庫請設定環境變數 `WOJAK_HOME=D:\Claude\WojakVideoMaker`，或執行 `python -m wojak setup` 下載素材。
1. **男聲**（👀 可不處理）：已由 K1 自動備援（YunJhe 失敗 3 次改用 Yunxi）；若仍不接受大陸口音，可再回覆決定等 YunJhe 恢復或評估 Piper。

## 已處理（2026-11-26 完成批次）

- 原 3 **角色預設圖**：K2 完成；素材庫頁可設為／清除角色預設圖，自動挑圖優先使用。
- 原 4 **表情不足**：K3 完成素材庫手動標表情；找不到符合表情時用同角色其他圖。
- 原 5 **字幕重複**：K4 完成「燒入底部字幕」設定，預設關閉；SRT 照常輸出。
- 原 6 **exe 大小**：K5 依指示維持現狀（490.8 MB），報告已記錄。
- 原 8 **排程**：2026-11-26 已改由 Kilo 執行，Claude 排程停用。

## 跨電腦接續（GitHub）

- 遠端：https://github.com/wahaha232/WojakVideoMaker（private）
- 第一次在家用電腦：`git clone https://github.com/wahaha232/WojakVideoMaker.git`，再 `py -3.12 -m venv .venv`、`.\.venv\Scripts\python -m pip install -r requirements.txt`
- 不進 git：`.venv`、`assets/library`、`assets/cache`、`output`、`tmp`、`dist`、`build`；家用電腦要自備素材庫（或依 PROGRESS 的同意範圍重新下載）與快取。
- 接續流程：先 `git pull`，讀 `PROGRESS.md`、`BUGFIX_清單_2026-11-27.md`、`README.md`，從第一個未完成的 P0 開始；12:00～14:00 施工，13:50 後不開始新項目。
- 驗證指令（用 `.venv`）：
  - `.\.venv\Scripts\python -m unittest discover -s tests -t .`
  - `.\.venv\Scripts\python tools\gui_smoke.py`
  - `.\.venv\Scripts\python tools\gui_flow_test.py`
  - `$env:WOJAK_HOME="D:\Claude\WojakVideoMaker"; .\dist\WojakVideoMaker\WojakVideoMaker.exe --selftest "D:\Claude\WojakVideoMaker\tmp\exe_selftest"`
- 兩台電腦不要同時修改：動工前先 `git pull`，收工 commit 後再 push；若 push 被拒，先 `git pull --rebase` 再推。

## 使用者同意紀錄

### 2026-11-23：同意「只下載部分」Hugging Face 資料集 clayshoaf/Wojaks

同意的範圍（D3 依此執行，超出範圍要再問）：

- **只下載以下 22 個分類資料夾**：
  `5_Crying_Wojak`、`5_Feels_Good`、`5_Front_Wojak`、`5_Tired_Wojak`、`5_Withered_Wojak`、`5_Handsome_Wojak`、
  `5_Doomer`、`5_Doomer_Girl`、`5_Bloomer`、`5_Boomer`、`5_Zoomer`、`4_Yes_Chad`、`5_Grey_Chad`、`5_NPC`、
  `5_Soyjak`、`5_Smugjak`、`5_Brainlet`、`5_Brainiak`、`5_Rage`、`5_Grug`、`5_Yes_Honey`、`5_Trad_Wife`
- **不限制總量（2026-11-27 使用者指示）**：下載這 22 個分類的全部圖片。原本 2026-11-23 曾限 100 MB；現在 `dataset`／`setup` 預設不限總量，仍可用 `--limit-mb` 自行限制。下載前先用 HF API 算出大小，並記錄實際下載清單。
- **不下載**：
  - `1_Wojak.zip`（整個壓縮檔，不在 22 個分類清單內，避免重複與過大）
  - `5_Pepe`（Pepe 的作者有積極主張版權）
  - 跟性、政治、種族有關的分類，例如 Coomer、Hooker、Groomer、E-Thot、Blackjak、Poljak、Abusive_Wife 等
  - `5_unsorted`
- 存放位置：`D:\Claude\WojakVideoMaker\assets\library\`，並加進 .gitignore，不放進 git。

**實際下載（2026-11-24）**：22 個分類總共 6,448 張、1,378.6 MB，當時超過上限，所以每個分類平均約 4.4 MB，
合計 **512 張、96.7 MB**，失敗 0 張。2026-11-27 起預設改為**下載全部**，不再切分；可用 `--limit-mb` 限制。每張的路徑記錄在 `assets/library/download_log.json`。
另外：rembg 第一次執行時自動下載 u2net 模型 176 MB 到 `%USERPROFILE%\.rembg\models`（工具本身的模型，不是資料集）。

## 每日紀錄

<!-- 每天新增一段：日期、起始用量%、結束用量%、今天用了多少%、完成項目、未完成項目、問題 -->

### 2026-11-24（二）

- 用量：週額度起始 **38%** → 結束 **43%**，今天用了 **5%**；5 小時額度 44% → 79%
- 完成（每項都有 git commit）：
  - D1：專案骨架、YAML 格式檢查（一次列出全部問題）、範例劇情、暫用角色圖、card / dialog 畫面合成
  - D2：edge-tts 逐句配音（快取、重試 3 次）、逐句字幕＋SRT、FFmpeg 合成 MP4、`python -m wojak render`
  - D3：SQLite 素材庫、HF 部分下載器（同意範圍內 512 張 96.7 MB）
  - D4：關鍵字搜尋、手動匯入＋去背（白底快速法＋rembg）、算圖時從素材庫找角色圖。Imgflip（選做）沒做
  - D5：PySide6 主視窗、劇情頁、角色設定頁（素材預覽、聲音、試聽、套用）
  - D6：素材庫頁（搜尋、篩選、縮圖、匯入、標籤、隱藏、移除）
  - D7：預覽頁、輸出頁（背景執行緒、進度條）
  - D8：完整流程整合測試（只用介面）；表情同義詞、MP4 以標題命名
  - D9：提示詞範本＋剪貼簿貼上、縮圖、上傳文字、PyInstaller 打包＋`--selftest`
  - README
- 驗證：單元測試 13 個通過；gui_smoke 16 項、gui_flow_test 7 項通過（真的配音、真的算出 MP4，並比對影格）；
  命令列算出 32.08 秒 MP4（1920x1080 30fps H.264＋AAC，影音等長）；exe 兩種情境 `--selftest` 都算出 MP4
- 沒驗證到：配音實際聽起來如何（自動測試聽不到聲音，只量了音量）；檔案對話框、匯入對話框沒有自動測試；
  rembg 只測了合成的測試圖，沒測真實照片
- 問題：YunJhe 男聲失敗（見待處理 1）；素材混有政治變體（見待處理 2）
- 未完成：D10（需要使用者回覆）

### 2026-11-25（三）

- 用量：週額度起始 **64%** → 結束 **64%**，今天用了 **0%**（不到 1%）；5 小時額度 11% → 12%
- 使用者還沒回覆「待使用者處理」8 項，依規則不寫新功能，只重跑全部測試：
  - 單元測試 13 個：通過
  - gui_smoke 16 項：通過（真的配音、算出 32.08 秒 MP4）
  - gui_flow_test 7 項：通過（算出 7.97 秒 MP4，1920x1080 30fps H.264＋AAC，影格比對平均差異 1.42）
  - exe `--selftest`：通過（算出 32.08 秒 MP4，影音等長，rembg 可載入）
- 程式沒有修改。未完成：D10（仍等使用者回覆）

### 2026-11-26（四）

- 執行者：Kilo；時段 13:05～13:10
- 使用者仍未回覆「待使用者處理」7 項，也沒有 Kilo 工作清單，依規則不寫新功能，只跑回歸測試
- 測試結果（全部通過）：
  - 單元測試 13 個：通過（0.779 秒）
  - gui_smoke 16 項：通過（真的配音、算出 32.08 秒 MP4，進度 10/10）
  - gui_flow_test 7 項：通過（算出 7.97 秒 MP4，1920x1080 30fps H.264＋AAC，影格比對平均差異 1.42）
  - exe `--selftest`：通過（Exit Code 0，算出 32.08 秒 MP4，1,026,018 bytes，影音等長，rembg 可載入）
- 程式沒有修改；測試前後 git 工作區乾淨，測試產物都在 `tmp/`、`assets/cache/`
- 問題：提示詞文件的 exe 測試指令少了輸出資料夾參數，照抄會開介面卡住（見「目前狀態」的正確指令）
- 未完成：D10（仍等使用者回覆）

### 2026-11-26（四）完成批次 K1～K6（13:14～14:02）

- 執行者：Kilo；時段 13:14～14:02（13:50 後不開始新項目；打包指令逾時，14:02 收尾）
- 完成（每項都有 git commit）：
  - K1 ✅ YunJhe 配音失敗 3 次後自動改用 Yunxi，render log 記錄哪幾句用備援；單元測試用 mock 驗證（9909d08）
  - K2 ✅ 角色預設圖：SQLite `character_defaults`（舊資料庫自動升級）、素材庫頁「設為／清除角色預設圖」、自動挑圖依序 #編號 → 預設圖 → 原規則；單元測試＋gui_smoke 實際操作（71ac80a）
  - K3 ✅ 素材庫手動標表情（原本已有，補單元測試與 gui_smoke 實際操作）（1e69ed4）
  - K4 ✅ 輸出頁「燒入底部字幕」勾選（QSettings 記住、預設關閉）；關閉時對話框照常、SRT 照常；gui_flow_test 抽影格確認底部無重複字幕（平均差異 2.04）（7b915da）
- 回歸測試（K5 前半）：
  - 單元測試 17 個：通過
  - gui_smoke 18 項：通過（新增「修改表情」「設為角色預設圖」）
  - gui_flow_test 10 項：通過（新增「字幕設定會記住且可關閉」「底部沒有重複字幕」「SRT 照常輸出」）
- K5 ✅ 已完成：
  - 重新打包完成：`dist\WojakVideoMaker\WojakVideoMaker.exe` 時間 13:38:04（exe 16,441,991 bytes；資料夾 490.8 MB）
  - 13:38 的第一次 selftest 卡住；18:02 用同樣指令手動重跑，Exit Code 0，48 秒算出 32.08 秒 MP4（977,198 bytes），rembg 可載入
  - 研判先前是暫時性卡住，重跑沒有重現
- K6：未開始
- 問題：第一次 exe selftest 卡住，重跑即通過（未重現）；K1～K5 驗收通過
- 待使用者處理：原 2 政治變體隱藏、原 7 實機試聽試用；男聲已自動備援（原 1，可不處理）

### 2026-11-26（四）完成批次續（18:00～18:10）

- 執行者：Kilo；時段 18:00～18:10（離峰）
- K5 ✅：先用限時 4 分鐘手動跑 exe selftest 成功（`tmp\exe_selftest_18`），再用標準路徑重跑，Exit Code 0、48 秒算出 32.08 秒 MP4（977,198 bytes）；13:38 的卡住沒有重現
- K6 ✅：更新 README（男聲備援、角色預設圖、表情標記、字幕設定、打包大小、selftest 指令）、寫 `reports\結案報告_2026-11-26.md`、PROGRESS 標記結案
- 最終回歸：單元 17 個、gui_smoke 18 項、gui_flow_test 10 項、exe selftest 全部通過
- 專案狀態：**已結案，等使用者實機試用**；仍需使用者：原 2 政治變體隱藏、原 7 實機試聽試用

### 2026-11-27（五）

- 執行者：Kilo；早上（實際動工時段 12:00～14:00）
- 依使用者提供的問題清單，建立 `BUGFIX_清單_2026-11-27.md`（P0／P1／P2 詳細內容與驗收），並把 18 個項目列進「Kilo 工作清單」
- 更新「跨電腦接續（GitHub）」：遠端 `https://github.com/wahaha232/WojakVideoMaker`（private）、clone／pull、測試與 exe selftest 指令
- 已建立 GitHub private repo 並推送 `master`，家用 Kilo 可直接 pull 接續
- 排程：12:00～14:00 修正；未完成 18:00～19:00 繼續；19:00 前仍未完成就停止新項目、更新進度、commit、push GitHub，交家裡 Kilo 接續
- 12:00 起從 P0-1 開始修正；本機已排定 12:00 喚醒，若改由家用電腦接手，避免兩台同時修改
### 2026-11-27（五）Bug 修正接手（家用 Kilo）

- 執行者：家用 Kilo；時段 09:00～09:55（使用者 08:57 交棒，確認公司電腦已停）
- 環境差異：這台只有 Python 3.10.6，改用 `py -3.10` 建 `.venv`（SQLite 3.37.2，支援 `RETURNING`）；`requirements.txt` 的 UTF-8 中文註解在 cp950 下會讓 pip 解析失敗，改成 ASCII 註解
- 素材：這台沒有 `assets\library`，依指示**不下載**資料集與模型；用 Pillow 產生 17 張本機測試圖（`tmp\make_test_library.py`，不進 git）供 gui_smoke／gui_flow 實際跑。原電腦的素材庫與 `%USERPROFILE%\.rembg\models` 仍建議複製過來
- 完成（P0-1～P2-7 共 18 項，每項都已更新上表並 commit／push）：
  - P0-1 打包腳本：改用 `.spec`，selftest 輸出 `tmp\exe_selftest`；exe 算出 32.08 秒 MP4、`rembg_import` true
  - P0-2 `CREATE_NO_WINDOW`：exe 重新算圖 12.8 秒；輪詢 `ConsoleWindowClass` 可見視窗 **0 次**
  - P0-3 concat 單引號跳脫：`tmp\P0-3_quote's dir` 實際算出 2.93 秒 MP4
  - P0-4 每個 resolver 自己的快取＋`with Image.open`：弱引用可回收、檔案可刪除
  - P1-1 TTS 原子寫入：兩執行緒同 key 併發、無 `.tmp` 殘留
  - P1-2 白底去背獨立遮罩：角色內洋紅像素保留
  - P1-3 匯入搬到 QThread＋QProgressDialog：gui_smoke 實際白底匯入、進度 1/1；**AI 模型未下載，AI 路徑未實測**
  - P1-4 取消／關窗／空路徑：取消 0.11 秒停止且無半成品；算圖中關窗 0.11 秒結束；空路徑不啟動
  - P1-5 預覽同步字幕設定：底部平均差異 9.12
  - P1-6 未存檔提醒：貼上／開啟／關閉取消都不覆蓋
  - P1-7 試聽 job 清理＋空 asset 阻擋：`_jobs` 為 0
  - P2-1 背景快取；P2-2 不燒字幕時 9 格 frames（7 句）、SRT 7 段；P2-3 `list_characters`／`RETURNING`／合併 UPDATE；P2-4 TTS 最多 3 句並行；P2-5 現場產圖；P2-6 新增測試；P2-7 清理
- 回歸：單元測試 **38 個通過**（1 skip：非 Windows 專用）；gui_smoke **31 項全通過**（退出碼 0）；gui_flow_test **10 項全通過**（7.97 秒 MP4、影格差異 1.35、底部差異 1.74）；exe selftest Exit Code 0（32.08 秒 MP4、664,927 bytes）
- 未驗證：rembg AI 去背（無模型）、素材庫真實圖片（未複製）、真人試聽
- 問題：家用電腦 Python 只有 3.10；原素材庫與 rembg 模型需從原電腦補

### 2026-11-27（五）原電腦接手驗證（13:10～13:15）

- 家用 Kilo 已先完成 P0～P2 並 push（origin/master `07806d1`），原電腦 pull 後接手驗證
- 原電腦重跑：單元測試 **38 個通過（1 skip）**、gui_smoke **31 項通過**、gui_flow_test **10 項通過**、重新打包 exe（490.8 MB）＋`--selftest` **Exit Code 0**（32.08 秒 MP4）
- 發現家中版本的 P1-1 併發測試在原電腦會出現 Windows `PermissionError`（`os.replace` 與讀取互卡）；已補上「同句鎖＋replace 重試」，commit `c291c32`，重跑全部通過
- 專案狀態：**Bug 修正全部完成，等使用者實機試用**；無下一個工作項目

### 2026-11-27（五）13:55 交接

- 最後補強：exe `--selftest` 缺參數改為 4 秒內 Exit 2（不再開介面卡住）；重新算圖前清空舊 frames；新增取消中 TTS 與重算殘留測試
- 單元測試 **40 個通過（1 skip）**；exe 重新打包後 selftest 仍 Exit 0
- 建立 `HANDOFF.md`：列出已完成 18 項、待完成（僅驗證與使用者事項）、18:00～18:55 接續、19:00 家裡 PC 接手步驟
- 排程：13:55 更新交接並 push；18:00～18:55 再回歸／檢查；18:55 收尾 push；19:00 後家裡 PC 接手
- 待完成：無程式修正；只剩 AI 去背真實照片、使用者實機試聽；這台電腦不下載素材，家裡 PC 測試後經同意再下載
- 新增下載方式：`python -m wojak setup`（同意範圍素材＋u2net 模型）、`python -m wojak model download`；已實測模型載入，README／HANDOFF 已更新。這台電腦不下載素材；家裡 PC 先測試再下載。
- 清理垃圾：刪除 `tmp`、`build`、`assets/cache`、`__pycache__`、`.kilo.lock`、`WojakVideoMaker_全部程式碼.txt`；保留 `.venv`、`assets/library`、`dist`、`output`（約省 90 MB）
- GitHub 全新 clone 驗證：**單元 40 個通過（1 skip）**、CLI `--help` 正常、卡片劇情實際算出 0.50 秒 MP4（不需要本地素材庫或模型）
- 新電腦流程：clone → `.venv` → `pip install -r requirements.txt` → 先用暫用圖測試 → 經使用者同意再 `python -m wojak setup` 下載素材／模型
- 素材下載取消總量上限（2026-11-27 使用者指示）：`dataset`／`setup` 預設**不限總量**；`dataset plan` 實測 6,448 張、1,378.6 MB（可加 `--limit-mb` 自行限制）。人物／表情／場景與手動匯入都沒有檔案大小限制。
- 2026-11-27 使用者指示：**現在不要下載**。只跑過 `dataset plan`（抓檔清單，沒有下載圖片／模型）；沒有執行 `setup`、`dataset download`、`model download`。**這台電腦不下載素材**，本機保留現有 `assets/library`；家裡 PC 先測試，經使用者明確同意後再下載。

### 2026-11-27（五）13:55 交接完成

- 交接文件 `HANDOFF.md` 已更新；交接前最新 commit `8d47f8c`（本文件另有一筆提交，請以 `git log -1` 為準）
- 驗證：單元 **40 個通過（1 skip）**；`dataset plan` 6,448 張、1,378.6 MB（只抓清單、無下載）；GitHub 全新 clone 單元 40 通過＋卡片 MP4 0.50 秒；exe selftest Exit 0、缺參數 Exit 2
- 下載政策：這台電腦不下載素材／模型；家裡 PC 先測試，經使用者同意再下載
- 已 commit／push，並發 Telegram 交接報告
- 18:00～18:55 再回歸／檢查（不下載）；18:55 收尾 push；19:00 家裡 PC 接手

### 2026-11-27（五）18:00～18:55 回歸

- 執行者：原電腦 Kilo；時段 18:13～18:22
- 沒有下載素材或模型；保留現有 `assets/library`
- 單元測試 **41 個通過（1 skip）**（新增 dataset.plan 預設無上限測試）
- `gui_smoke` 31 項通過（兩個情境）；`gui_flow_test` 10 項通過（7.97 秒 MP4）
- 重新打包 exe＋`--selftest` Exit 0（32.08 秒 MP4、978,295 bytes）；缺參數 Exit 2
- `dataset plan` 無上限 6,448 張／1,378.6 MB；`--limit-mb 100` 512 張／96.7 MB（只跑計畫，沒下載）
- 再次清理 `tmp`、`build`、`assets/cache`，約省 66.4 MB；保留 `dist`、`assets/library`、`output`
- 沒有新程式問題；18:55 收尾 push，19:00 家裡 PC 接手

### 2026-11-27（五）家用電腦搬移與素材下載（19:50～22:25）

- 依使用者指示，將整個專案從 `D:\Claude\WojakVideoMaker` 搬到 **`G:\WojakVideoMaker`**（robocopy /MOVE：21,086 檔、1.555 GB），舊路徑已移除
- venv 的啟動器寫死舊路徑，改用 `G:\Python312\python.exe`（3.12.10、SQLite 3.49.1）重建 `.venv` 並重裝 requirements
- 依目前預設（不限總量）下載同意範圍 22 分類素材：**6,448 張、1,378.6 MB（1,445,593,357 bytes）、失敗 0**；逐張 Pillow 驗證 0 失敗，DB 6,448 筆、索引與縮圖各 6,448
  - 先依 pull 前的 100 MB 額度抓了 512 張（96.7 MB），pull 到最新程式（預設不限）後補齊其餘；官方循序下載太慢（約 2～3 秒/張），補齊階段用一次性平行抓檔（`tmp/fast_fetch.py`，不進 git），檔案清單與中繼資料與官方 `dataset download` 相同
- 素材全部位於 `G:\WojakVideoMaker\assets\library`；C/D/E/F 沒有素材，原本 D: 的專案資料夾已不存在
- 用 3.12 重新打包 exe（488.8 MB）；回歸（完整素材）：單元 41 通過（1 skip）、gui_smoke 31 項、gui_flow 10 項（7.97 秒、影格差異 1.51）；exe selftest exit 0（32.08 秒、1,100,819 bytes、rembg 可載入）；exe 算圖命令視窗 0 次
- 未下載 rembg u2net 模型（模型不是素材，且會放 C:），AI 去背仍未實測

### 2026-11-27（五）Code Review 修正（22:55～23:15）

- 依兩份 Review 修正可靠性與邊界條件（不改劇情格式、素材範圍與下載政策）
- 執行緒生命週期：
  - RenderWorker 的 out_dir 就是本次實際輸出路徑；取消清理不再看輸入框（使用者中途改路徑也不會清錯資料夾）
  - 移除 QThread.terminate()；關窗改成「取消 → 最多等 8 秒 → 未停就保持視窗並在 worker.finished 後自動關閉」
  - ImportWorker 最外層例外會回報；LibraryPage 的 close() 改名 shutdown()，匯入未停就回傳 False，視窗等它結束
  - RenderWorker 的 AssetResolver 初始化移進 try，初始化失敗也會走 failed 訊號
- 字幕與輸出：
  - 燒字幕時保留 LEAD_IN 的無字幕 lead frame，第一句從 LEAD_IN（含 offset）後才出現；SRT 同步
  - MP4 成功後縮圖／上傳文字失敗只記警告，不再把整次算圖判定失敗
  - 縮圖表情選擇改成使用次數優先，同次數才偏好非 neutral
- 下載與打包：
  - dataset 改串流到 .part、驗證大小、原子替換、路徑安全檢查；移除未使用的 _get_json；批次 add 減少 commit
  - selftest 產生 ok 欄位並用 app.exit(0/1)；build_exe.ps1 檢查 ExitCode 與 JSON/MP4；缺參數 Exit 2、失敗 Exit 1（已實測）
- 其他：
  - 統一 safe_slug（paths.py）；預覽快取上限 30 張（LRU）
  - card duration 加 math.isfinite；數字型文字欄位加註解
  - 字型候選增加跨平台備援、錯誤列出嘗試路徑
  - tts 快取 WAV 損壞會重產；_cache_locks 改 WeakValueDictionary
  - render 字幕時間軸計算合併；新增 tools/export_code_txt.py、tools/gui_close_test.py
  - 新增測試：paths、publish、dataset、script nan/inf、font 錯誤、library 批次 commit、tts 損壞快取、render lead-in/縮圖失敗、GUI 預覽快取上限與取消清理路徑
- 回歸：單元 **56 通過（1 skip）**；gui_smoke **33 項**；gui_flow **10 項**；gui_close **0.22 秒**；exe 重新打包（488.8 MB）selftest **Exit 0**（32.08 秒、1,100,631 bytes）；缺參數 **Exit 2**、壞輸出路徑 **Exit 1**
- 程式碼 TXT 已用新工具重新產生（45 個檔案、4,849 行；產生檔不進 git）
- 未處理（刻意保留）：劇情文字長度限制、相對圖檔以劇情檔為基準、縮圖標題超長處理、資料目錄不可寫的替代路徑、GUI 測試 monkeypatch context manager；AI 去背仍因無模型未實測