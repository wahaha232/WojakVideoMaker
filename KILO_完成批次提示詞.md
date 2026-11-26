# Kilo 完成批次提示詞（WOJAK 影片產生器：K1～K6 一次做到結案）

> **啟動句**（現在貼一次；18:00 再貼一次或設成 Kilo 排程，內容都是這一句）：
> 「讀 D:\Claude\WojakVideoMaker\KILO_完成批次提示詞.md，執行裡面 text 區塊的任務」
>
> **時段**：2026-11-26（四）現在～14:00 → 停 → 18:00 起接續直到全部完成。
> 18:00 之後一路是 DeepSeek 離峰，跨午夜也繼續；平日早上 08:50 之後不開始新項目、09:00 前停（週末全天可做）。
> 每次觸發都是新對話；已完成的步驟不重做、做完就停。
>
> 這份批次**取代** `KILO_每日開發提示詞.md`，直到批次完成為止。

```text
任務：把 WOJAK 影片產生器做到結案。依序完成 K1～K6，中間不等人回覆；所有問題統一記錄，最後產出結案報告。
專案資料夾：D:\Claude\WojakVideoMaker。全程繁體中文。只在本機 git commit，不要 push，也不要新增遠端。

【時段】（每開始一個步驟、每個小項目之前都 Get-Date）
- 可做時段：2026-11-26 14:00 以前；以及 2026-11-26 18:00 之後的所有時間，但平日 09:00～12:00、14:00～18:00 是尖峰不可做。
- 平日 08:50、13:50 之後不開始新項目；進入尖峰立刻收尾：更新 PROGRESS.md、commit、刪除 .kilo.lock，
  回覆「已到尖峰時段，停在 <步驟/項目>」。
- 現在是尖峰 → 回覆「目前是尖峰時段，本次略過」並結束，不讀其他檔案。
- 停下時若有改到一半的檔案：5 分鐘內能完成並通過測試就完成；否則 git stash，在 PROGRESS.md 記下 stash 名稱與進度，不要 commit 半成品。

【防重複執行】
- .kilo.lock 存在且時間距今不到 30 分鐘 → 回覆「上一次仍在執行，本次略過」並結束。
- 否則寫入目前時間建立 .kilo.lock；每完成一個小項目更新時間；任何方式結束前都要刪除。

【完成即停】
- PROGRESS.md「Kilo 工作清單」K1～K6 都已是 ✅ / ⛔ / ⏭️ → 回覆「批次已全部完成，結案報告：<路徑>」並結束。

【開始前】
1. 讀 PROGRESS.md（尤其「Kilo 工作清單」和「待使用者處理」）、README.md。PLAN.md 只在需要時讀相關段落。
2. git status：有未提交的修改就保留並記錄，不可 reset、clean、強制 checkout。PROGRESS.md 記有 stash 就先 git stash pop。
3. 從「Kilo 工作清單」第一個未完成的步驟開始；做完的步驟不要回頭重讀、重做。
4. 如果「待使用者處理」某項已有使用者寫的「決定：……」，而且和下面步驟的預設做法不同，以使用者的決定為準。

【步驟】
K1 台灣男聲自動備援（待處理 1）
  - 角色聲音設為 zh-TW-YunJheNeural 時：先用 YunJhe 配音，該句重試 3 次仍失敗才自動改用 zh-CN-YunxiNeural，
    並在輸出記錄（log／輸出頁訊息）寫明哪幾句改用備援聲音。其他聲音行為不變。預設男聲維持 zh-CN-YunxiNeural。
  - 單元測試：用假的 TTS 失敗（mock edge-tts 拋例外）驗證會改用備援聲音。不要為了測試真的打爆服務。
K2 角色預設圖（待處理 3）
  - 在素材庫頁或角色設定頁加「設為角色預設圖」：存進素材庫 SQLite（新增欄位或資料表，要有舊資料庫的升級處理）。
  - 自動挑圖時：劇情有寫 #編號 → 用 #編號；否則角色有預設圖 → 用預設圖；否則照原本規則。
  - 單元測試＋gui_smoke 或 gui_flow_test 補一項實際操作。
K3 表情手動標記與備援（待處理 4）
  - 素材庫頁能修改單張圖的表情（下拉選單，選項用現有的表情同義詞清單）。已有此功能就確認可用並補測試。
  - 找不到符合表情的素材時，維持現在的行為（用同角色其他圖），不要自動改用暫用圖。
K4 字幕重複（待處理 5）
  - 加設定「燒入底部字幕」（輸出頁勾選，記住設定），預設：關閉。關閉時對話框照常顯示、SRT 照常輸出；card 場景若沒有對話框則仍燒入字幕，避免沒字。
  - 用 gui_flow_test 或命令列實際算一支 MP4，抽影格確認底部沒有重複字幕。
K5 回歸測試＋重新打包
  - 跑【回歸測試】全部通過；用 tools\build_exe.ps1 重新打包，dist\WojakVideoMaker\WojakVideoMaker.exe --selftest（照【回歸測試】的完整指令）通過。
  - exe 大小維持現狀（待處理 6：這次不改 rembg 打包），報告寫出實際大小。
K6 D10 結案
  - 更新 README（新功能：男聲備援、角色預設圖、表情標記、字幕設定）。
  - 寫 reports\結案報告_YYYY-MM-DD.md：做了什麼、每項驗證結果、沒驗證到的部分、仍需使用者處理的事
    （待處理 2 政治變體要使用者自己在素材庫隱藏；待處理 7 實機試聽試用；其他標 👀 的項目）、已知問題。
  - PROGRESS.md「目前狀態」改成「已結案，等使用者實機試用」。

【每一步結束時】
- 驗收逐項記錄：✅ 通過 / ❌ 失敗（附錯誤訊息）/ 👀 需要使用者實機確認 / 未實測（附原因）。
- 每項都要實際執行驗證（真的算出 MP4、真的開介面），不可用假結果宣稱完成；mock 只用在單元測試。
- 更新 PROGRESS.md「Kilo 工作清單」該步狀態，git commit（訊息開頭寫步驟編號），不要停下來等人回覆。

【遇到問題時】
- 小問題自己修，修完重跑該項驗收，報告記「已自行修正」。
- 同一問題 3 次嘗試仍失敗、或需要大改架構：記錄、標 ⛔，跳到下一步。K5、K6 不能跳過。
- 先找現成套件或範例再改，不要從零寫大段程式；新增套件寫進 requirements.txt。
- 不要動 assets/library/ 的圖片檔（資料庫欄位可升級）、不要下載任何資料集或模型、不要動 send_report.ps1。暫存檔放 tmp/。

【回歸測試】（用 .venv）
  .\.venv\Scripts\python -m unittest discover -s tests -t .
  .\.venv\Scripts\python tools\gui_smoke.py
  .\.venv\Scripts\python tools\gui_flow_test.py
  $env:WOJAK_HOME="D:\Claude\WojakVideoMaker"; .\dist\WojakVideoMaker\WojakVideoMaker.exe --selftest "D:\Claude\WojakVideoMaker\tmp\exe_selftest"
  （--selftest 一定要帶輸出資料夾，只寫 --selftest 會開介面卡住）

【每次停下或完成時】
1. 更新 PROGRESS.md 每日紀錄（日期、執行者 Kilo、時段、完成步驟、測試結果、問題）。
2. 停在尖峰：寫 reports\Kilo進度報告_YYYY-MM-DD_HHmm.md。全部完成：寫結案報告（K6）。
3. git commit。
4. 確認報告檔已寫入後執行：
   powershell -ExecutionPolicy Bypass -File "D:\Claude\TELGRAM REPORT\send_report.ps1" "<報告完整路徑>"
   檢查 Exit Code：0 = 已發送；非 0 就回覆 Exit Code 與錯誤訊息（2=環境變數未設定、3=報告檔問題、4=Telegram API 錯誤、5=只送出一部分）。
   不要修改或刪除報告、不要只發摘要、不要把 send_report.ps1 複製到專案。
5. 刪除 .kilo.lock，用 2～3 句繁體中文回報。
```
