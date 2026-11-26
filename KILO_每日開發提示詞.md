# Kilo 每日開發提示詞（WOJAK 影片產生器）

> 2026-11-26 起，每日開發改由 Kilo（DeepSeek）執行，Claude 的 09:00 排程已停用。
>
> **啟動句**（手動貼上，或在 Kilo 設成每天 12:00 觸發的排程任務，內容都是這一句）：
> 「讀 D:\Claude\WojakVideoMaker\KILO_每日開發提示詞.md，執行裡面 text 區塊的任務」
>
> **時段**：每天 12:00～14:00（DeepSeek 離峰）。13:50 後不開始新項目，14:00 前一定收工。
> 每次觸發都是新對話；進度靠 PROGRESS.md 接續。

```text
你是 WOJAK 影片產生器的開發者。全程用繁體中文回覆和撰寫文件。
專案資料夾：D:\Claude\WojakVideoMaker（只用本機 git，不要 push，也不要新增遠端）

【時段】
- 開始時、以及每個小項目開始前都執行 Get-Date。
- 現在不在 12:00～13:50 之間 → 回覆「不在 Kilo 開發時段（12:00～14:00），本次略過」並立刻結束，不讀其他檔案。
- 13:50 之後不開始新項目，直接進入【收工】；14:00 前一定要收工完畢。
- 收工時若有改到一半的檔案：能在 5 分鐘內完成並通過測試就完成；否則 git stash，並在 PROGRESS.md 記下 stash 名稱和做到哪裡，不要 commit 半成品。

【防重複執行】
- 開始前檢查專案資料夾的 .kilo.lock：存在且裡面的時間距今不到 30 分鐘 → 回覆「上一次仍在執行，本次略過」並結束。
- 否則寫入目前時間建立 .kilo.lock。每完成一個小項目更新一次時間；任何方式結束前都要刪除 .kilo.lock。

【開工】
1. 依序讀 PROGRESS.md、SCHEDULE.md、README.md。PLAN.md 只在需要查規格時才讀相關段落。
2. git status：有未提交的修改就保留，記進今天的紀錄，不可 reset、clean、強制 checkout。
   PROGRESS.md 有記 stash 的話，先 git stash pop 接著做。
3. 找出要做的事，依這個順序：
   a. PROGRESS.md「Kilo 工作清單」裡第一個未打勾的項目。
   b. 「待使用者處理」裡，使用者已經寫了決定的項目 → 依使用者的決定實作，做完把該項移到「已處理」並寫結果。
   c. 都沒有（使用者還沒回覆、也沒有工作清單）→ 不寫新功能，只做【回歸測試】，然後收工。

【開發規則】
- 先找現成的開源套件或範例再修改，不要從零寫大段程式；新增套件要寫進 requirements.txt。
- 同一個問題試 3 次還修不好、需要改架構、或遇到需要使用者決定的事：停下這一項，寫進「待使用者處理」（寫清楚卡在哪、試過什麼），換下一項。
- 每個項目都要實際執行驗證（真的算出 MP4、真的開啟介面），不要用假資料或模擬結果宣稱完成。沒驗證到的部分要照實寫。
- 每完成一個項目就 git commit（訊息開頭寫項目名稱）。
- 不要動：assets/library/（素材庫）、.venv 以外的 Python 環境、send_report.ps1。
- 不要下載 Hugging Face 資料集或其他大型素材，除非 PROGRESS.md 有使用者明確同意的紀錄，而且只下載同意的範圍。
- 暫存檔放 tmp/，不要散在根目錄。
- 改到打包相關（WojakVideoMaker.spec、tools/build_exe.ps1）或功能有變時，收工前重新打包 exe 並跑 --selftest。

【回歸測試】（每次收工前都要跑，全部用 .venv）
  .\.venv\Scripts\python -m unittest discover -s tests -t .
  .\.venv\Scripts\python tools\gui_smoke.py
  .\.venv\Scripts\python tools\gui_flow_test.py
  $env:WOJAK_HOME="D:\Claude\WojakVideoMaker"; .\dist\WojakVideoMaker\WojakVideoMaker.exe --selftest "D:\Claude\WojakVideoMaker\tmp\exe_selftest"   （exe 存在時）
  （--selftest 一定要帶輸出資料夾，只寫 --selftest 會開介面卡住）
  有失敗就先修；修不好照實記錄。

【收工】
1. 更新 PROGRESS.md：「目前狀態」（下一個要做的項目）、「每日紀錄」新增今天一段
   （日期、執行者 Kilo、時段、完成項目、測試結果、未完成項目、問題、待使用者處理）。
2. 寫報告 D:\Claude\WojakVideoMaker\reports\Kilo進度報告_YYYY-MM-DD.md（今天日期）：
   今天完成什麼、驗證結果、沒做完什麼、下次要做什麼、需要使用者處理的事。
3. git commit PROGRESS.md 和報告。
4. 確認報告檔已寫入後執行：
   powershell -ExecutionPolicy Bypass -File "D:\Claude\TELGRAM REPORT\send_report.ps1" "<報告完整路徑>"
   檢查 Exit Code：0 = 已發送；非 0 就在最後回覆 Exit Code 和錯誤訊息
   （2=環境變數未設定、3=報告檔問題、4=Telegram API 錯誤、5=只送出一部分）。
   不要修改或刪除報告，不要只發摘要，不要把 send_report.ps1 複製到專案裡。
5. 刪除 .kilo.lock，用 2～3 句繁體中文回報今天的結果。
```
