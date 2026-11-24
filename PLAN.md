# WOJAK 影片產生器：規劃與開源評估報告

日期：2026-11-23
狀態：規劃中，尚未寫程式

## 1. 需求（已確認）

| 項目 | 決定 |
|---|---|
| 影片規格 | 一般影片，橫式 16:9（1920x1080） |
| 劇情來源 | 先用 ChatGPT / Gemini 產生後貼上；之後可以改接本地 LLM |
| 上傳 YouTube | 先手動上傳；之後看效益再評估自動上傳 |
| 主程式 | 優先找開源專案來套用 |
| 素材 | 希望在程式裡搜尋網路上的迷因圖，下載到本地 |
| 配音 | 先用免費資源 |
| 形式 | 桌面程式（有介面） |

## 2. 開源專案評估

| 專案 | 符合程度 | 授權 | 結論 |
|---|---|---|---|
| [ozguradmin/wojak](https://github.com/ozguradmin/wojak) | 最高：專門做 Wojak 劇情影片，有 dialog / card / evidence 三種場景，用 YAML 寫腳本，以 Pillow＋ffmpeg 算圖，內建 Wojak 圖庫搜尋 | **沒有 LICENSE 檔** | 沒有授權就等於保留所有權利，**不能直接複製程式碼**。只能參考它的場景設計和流程概念，程式要自己寫。另外它是土耳其文、只有命令列、輸出直式影片。 |
| [estebanstifli/LocalText2Voice](https://github.com/estebanstifli/LocalText2Voice) | 中：PySide6 桌面程式，有分鏡時間軸、多種 TTS、Whisper 字幕、輸出 MP4 | MIT（部分 TTS 模型是 CC BY-NC，不能商用） | 功能太大、偏向有聲書。可以參考它的 PySide6 架構和字幕產生方式（MIT 可以合法引用，但要保留授權聲明）。 |
| [itsPremkumar/Automated-Video-Generator](https://github.com/itsPremkumar/Automated-Video-Generator) | 中低：腳本轉影片，用 Remotion（Node.js）算圖 | MIT | 技術棧不同（Node / Remotion），也不是角色對話的形式，不建議採用。 |
| [harry0703/MoneyPrinterTurbo](https://github.com/topics/video-automation) | 低：用關鍵字產生短影片，素材是實拍影片 | MIT | 跟 Wojak 對話劇情的形式不同。 |
| [flodlol/Reel-Generator](https://github.com/flodlol/Reel-Generator)、[gabrielkheisa/meme-generator](https://github.com/gabrielkheisa/meme-generator) | 低：迷因短片拼接 | — | 不採用。 |

**結論：沒有可以直接套用的完整開源專案。** 最接近的 ozguradmin/wojak 沒有授權條款，不能拿它的程式碼。
建議**自己寫主程式**，參考它的場景設計，用成熟的開源元件（PySide6、Pillow、FFmpeg、edge-tts）組起來。工作量不大，而且整套程式碼的授權都清楚。

## 3. 素材：能不能在程式裡搜尋網路迷因圖再下載？

**可以，但要選對來源。** 評估如下：

| 來源 | 方式 | 評估 |
|---|---|---|
| Hugging Face 資料集 [clayshoaf/Wojaks](https://huggingface.co/datasets/clayshoaf/Wojaks) | 一次下載後建本地索引，在程式裡用關鍵字搜尋 | **建議當主要來源。** 從 wojakparadise.net 爬下來，超過一萬張，總共約 3.66 GB，資料集標示 WTFPL。ozguradmin/wojak 也是用這份資料集，並說是透明 PNG（尚未自行驗證）。注意：WTFPL 是整理資料集的人標示的，原圖作者的權利並不明確。 |
| Imgflip API（`get_memes`） | 免費，取得熱門前 100 個模板 | 可以當補充來源。但免費版**不能用關鍵字搜尋**，搜尋要付費（每月 9.99 美元）。 |
| 手動匯入 | 把圖拖進程式，自動去背後加入素材庫 | **一定要有。** 自己找到或自己畫的圖都從這裡進來。 |
| 直接爬 Know Your Meme、Google 圖片 | — | **不建議**：沒有公開 API，違反服務條款，圖片版權也不明確。 |

建議做法：素材庫採「本地優先」。
1. 第一次使用時，由使用者確認後下載 HF 資料集（或只下載部分分類），建立縮圖和標籤索引（SQLite）。
2. 程式內用關鍵字、角色、表情搜尋本地素材庫。
3. 支援手動匯入，用 rembg 自動去背。
4. Imgflip 熱門模板當選用的補充來源。

**版權提醒：** 迷因圖的版權大多不明確，用在要營利的 YouTube 頻道上有被檢舉的風險。長期建議自己重畫一套常用角色（以上不構成正式法律建議，如需確認請諮詢專業人士）。

## 4. 建議技術棧

| 層 | 選擇 | 原因 |
|---|---|---|
| 語言 | Python 3.11+ | 影像、TTS、AI 相關套件最完整 |
| 介面 | PySide6（Qt，LGPL） | 正式的桌面介面，可以打包成 exe |
| 腳本格式 | YAML（場景、角色、表情、台詞） | 人看得懂，ChatGPT / Gemini 也容易照格式輸出 |
| 畫面合成 | Pillow | 疊背景、角色、對話框、字幕 |
| 影片輸出 | FFmpeg（直接呼叫） | 1920x1080、30fps、H.264＋AAC |
| 配音 | edge-tts（免費、中文聲音自然） | 每個角色指定不同聲音。備案是 Piper（離線）。注意 edge-tts 不是微軟官方 API，有可能失效。 |
| 字幕 | 依 TTS 回傳的時間點產生 SRT，燒進畫面 | 不需要另外跑 Whisper |
| 素材索引 | SQLite | 標籤、角色、表情、縮圖 |
| 去背 | rembg | 手動匯入的圖用 |
| 打包 | PyInstaller | 產生桌面 exe |

## 5. 劇情產生流程

1. 程式提供一份「**劇情提示詞範本**」，一鍵複製後貼到 ChatGPT / Gemini，要求它照 YAML 格式輸出。
2. 把結果貼回程式，程式檢查格式；角色或表情在素材庫找不到時提示修改。
3. 之後可以改接本地 LLM（例如 Ollama），讓程式直接產生劇情。

YAML 範例（假設資料）：

```yaml
title: 第一天上班
characters:
  doomer: { asset: doomer, voice: zh-TW-YunJheNeural }
  boss:   { asset: chad,   voice: zh-TW-HsiaoChenNeural }
scenes:
  - type: card
    text: 星期一早上 8:59
  - type: dialog
    background: office
    lines:
      - { who: boss,   emotion: smile, text: 歡迎加入我們的大家庭！ }
      - { who: doomer, emotion: cry,   text: 我只是來領薪水的…… }
```

## 6. 介面規劃

1. **劇情頁**：貼上 YAML，檢查格式，顯示場景列表
2. **素材庫頁**：搜尋、預覽、匯入、去背、標籤
3. **角色設定頁**：角色對應的素材和聲音，可以試聽
4. **預覽頁**：逐場景預覽畫面，可以單獨重新產生
5. **輸出頁**：算出 MP4、縮圖、標題、說明、標籤文字（方便手動上傳）

## 7. 開發階段

| 階段 | 內容 | 驗收標準 |
|---|---|---|
| P1 | 核心流程（命令列）：YAML → 畫面 → TTS → 字幕 → MP4 | 用範例劇情產生一支可以播放的影片 |
| P2 | 素材庫：下載 HF 資料集（先下載部分）、建 SQLite 索引、搜尋 | 用關鍵字找得到圖並套用 |
| P3 | PySide6 介面：上面五個頁面 | 不用命令列就能完成整個流程 |
| P4 | 提示詞範本、縮圖、上傳文字、打包成 exe | 桌面上點兩下就能用 |
| P5（選做） | 本地 LLM、YouTube 自動上傳 | 看效益再決定 |

## 8. 注意事項

- 影片要手動上傳，所以第一版不用處理 YouTube API 的驗證、配額和 OAuth 問題。
- 為了營利，每支影片要有原創劇情，避免被判定為「大量重複內容」。
- 背景音樂只用 YouTube 音效庫或免版稅素材。
- 劇情避開政治或仇恨類的 Wojak 變體。
- HF 資料集約 3.66 GB，第一次下載前要讓使用者確認，可以只下載部分分類。
