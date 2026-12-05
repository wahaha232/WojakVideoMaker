# WOJAK 影片產生器

貼上 YAML 劇情 → 自動配音、找角色圖、上字幕 → 輸出 1920x1080 MP4，另外產生 YouTube 縮圖和上傳文字。

## 使用方式

### 介面（建議）

```powershell
.\.venv\Scripts\python -m wojak.gui
```

或執行打包版 `dist\WojakVideoMaker\WojakVideoMaker.exe`。

1. **劇情**：按「複製提示詞範本…」輸入主題 → 貼到 ChatGPT / Gemini → 複製它的回覆 → 按「從剪貼簿貼上」（會自動取出 YAML 區塊並檢查格式）
2. **角色設定**：每個角色的素材、聲音，可以預覽圖、試聽；素材可以填 `#編號` 固定用素材庫的某一張，沒填時優先用素材庫設定的「角色預設圖」；改完按「套用到劇情」
3. **素材庫**：搜尋、篩選、匯入圖片（自動去背）、改角色／表情／標籤、設為角色預設圖、隱藏（隱藏的不會被自動挑選）
4. **預覽**：逐句看畫面，素材庫改過後按「全部重新產生」
5. **輸出**：開始算圖（需要網路產生配音）；「燒入底部字幕」預設關閉（對話框已顯示台詞，SRT 仍會輸出），完成後顯示縮圖和上傳文字

### 命令列

```powershell
.\.venv\Scripts\python -m wojak check examples\第一天上班.yaml     # 檢查格式＋每個角色表情會用哪張素材
.\.venv\Scripts\python -m wojak frames examples\第一天上班.yaml    # 只輸出畫面 PNG
.\.venv\Scripts\python -m wojak render examples\第一天上班.yaml    # 算出 MP4、SRT、縮圖、上傳文字
.\.venv\Scripts\python -m wojak library stats                      # 素材庫統計
.\.venv\Scripts\python -m wojak library search chad --emotion smug
.\.venv\Scripts\python -m wojak library add 圖.png --character doomer --emotion cry --cutout auto
```

## 劇情格式

見 `wojak/script.py` 開頭的說明和 `examples/第一天上班.yaml`。

- 場景：`card`（字卡）、`dialog`（對話）
- 表情：neutral、smile、cry、angry、smug、sad、shock（常見英文同義詞會自動轉換，例如 happy→smile、tired→sad）
- 背景：office、home、street、night、default，或圖檔路徑
- 嘴巴動畫：角色的 `mouth` 設成 `true` 就會在台詞播放時開合（預設位置在角色圖 50%、65%）；位置不對時改寫 `mouth: [x, y]`（0～100 的寬高百分比）微調，`false` 或不寫就不畫。範例見 `examples/嘴巴動畫.yaml`。

## 配音與字幕

- **男聲備援**：`zh-TW-YunJheNeural` 失敗 3 次會自動改用 `zh-CN-YunxiNeural`，輸出頁紀錄會寫出哪幾句用了備援；其他聲音行為不變。
- **底部字幕**：預設不燒進畫面（對話框已經顯示台詞），可在輸出頁勾選「燒入底部字幕」，設定會記住；`subtitles.srt` 一律輸出。
- 字卡場景維持原本的大字顯示；表情可在素材庫頁手動修改。

## 安裝（開發）

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

- FFmpeg 用 `imageio-ffmpeg` 內附的執行檔，不用另外安裝
- 第一次用 AI 去背時，rembg 會下載 u2net 模型（約 176 MB）到 `%USERPROFILE%\.rembg\models`
- 配音用 edge-tts（需要網路，不是微軟官方 API，可能失效）

## 新電腦下載素材與模型

```powershell
# 一次下載：同意範圍的素材（22 個分類、預設不限總量，全部約 1,378 MB）＋ rembg u2net 模型（約 176 MB）
.\.venv\Scripts\python -m wojak setup

# 只下載素材（先看計畫，再下載；--limit-mb 可限制總量，0=不限）
.\.venv\Scripts\python -m wojak dataset plan
.\.venv\Scripts\python -m wojak dataset download

# 只下載模型
.\.venv\Scripts\python -m wojak model download
```

- `setup`／`dataset download` 只抓 `PROGRESS.md` 同意範圍內的分類，已存在的檔案會跳過；預設**不限制總量**，可用 `--limit-mb 500` 自行限制。
- 模型預設放在 `%USERPROFILE%\.rembg\models`；也可以從原電腦複製（離線環境用）。

## 打包

```powershell
powershell -ExecutionPolicy Bypass -File tools\build_exe.ps1
```

輸出在 `dist\WojakVideoMaker`（約 491 MB，onedir）。素材庫、快取、輸出放在 exe 旁邊的 `assets`、`output`；
設定環境變數 `WOJAK_HOME` 可以指定其他位置（例如共用開發用的素材庫）。

## 測試

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -t .     # 單元測試
.\.venv\Scripts\python tools\gui_smoke.py                      # 介面冒煙測試（會真的配音、算圖）
.\.venv\Scripts\python tools\gui_flow_test.py                  # 完整流程整合測試
$env:WOJAK_HOME="D:\Claude\WojakVideoMaker"                    # 打包版自我測試（要指定輸出資料夾）
.\dist\WojakVideoMaker\WojakVideoMaker.exe --selftest "D:\Claude\WojakVideoMaker\tmp\exe_selftest"
```

## 資料夾

| 位置 | 內容 | 進 git |
|---|---|---|
| `wojak/` | 程式 | 是 |
| `assets/library/` | 素材庫（HF 下載的圖、手動匯入的圖、`library.db`、縮圖） | 否 |
| `assets/cache/` | 配音、暫用圖快取 | 否 |
| `output/` | 算出的影片 | 否 |

## 素材與版權

素材庫的圖來自 Hugging Face 資料集 clayshoaf/Wojaks 的部分分類（使用者同意範圍見 PROGRESS.md），
資料集標示 WTFPL，但原圖作者的權利並不明確。用在營利頻道前請自行評估風險（不構成法律建議，如需確認請諮詢專業人士）。
