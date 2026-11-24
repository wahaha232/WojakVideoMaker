# 開發進度

排程見 SCHEDULE.md，規格見 PLAN.md。

## 目前狀態

- 下一個要做：D1（11/24）
- 已完成：規劃（PLAN.md）、排程（SCHEDULE.md）

## 待使用者處理

（目前沒有）

## 使用者同意紀錄

### 2026-11-23：同意「只下載部分」Hugging Face 資料集 clayshoaf/Wojaks

同意的範圍（D3 依此執行，超出範圍要再問）：

- **只下載以下 22 個分類資料夾**：
  `5_Crying_Wojak`、`5_Feels_Good`、`5_Front_Wojak`、`5_Tired_Wojak`、`5_Withered_Wojak`、`5_Handsome_Wojak`、
  `5_Doomer`、`5_Doomer_Girl`、`5_Bloomer`、`5_Boomer`、`5_Zoomer`、`4_Yes_Chad`、`5_Grey_Chad`、`5_NPC`、
  `5_Soyjak`、`5_Smugjak`、`5_Brainlet`、`5_Brainiak`、`5_Rage`、`5_Grug`、`5_Yes_Honey`、`5_Trad_Wife`
- **總量上限 100 MB**（2026-11-23 使用者從 500 MB 改成 100 MB，只是開發測試用）。下載前先用 HF API 算出這些資料夾的總大小。超過 100 MB 時，每個分類平均分配額度（每個分類只下載前幾張），不要只下載排在前面的分類。記錄實際下載了哪些。
- **不下載**：
  - `1_Wojak.zip`（單一檔案約 1.04 GiB，超過上限）
  - `5_Pepe`（Pepe 的作者有積極主張版權）
  - 跟性、政治、種族有關的分類，例如 Coomer、Hooker、Groomer、E-Thot、Blackjak、Poljak、Abusive_Wife 等
  - `5_unsorted`
- 存放位置：`D:\Claude\WojakVideoMaker\assets\library\`，並加進 .gitignore，不放進 git。

## 每日紀錄

<!-- 每天新增一段：日期、起始用量%、結束用量%、今天用了多少%、完成項目、未完成項目、問題 -->
