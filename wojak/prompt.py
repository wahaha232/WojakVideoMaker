"""劇情提示詞範本：一鍵複製後貼到 ChatGPT / Gemini，要求照 YAML 格式輸出。"""
from __future__ import annotations

from .script import EMOTIONS

TEMPLATE = """請幫我寫一支 Wojak 迷因短劇的劇本，主題是：{topic}

要求：
1. 全部使用繁體中文台詞，口語、好笑、有反轉，總長約 {lines} 句台詞（影片約 1～2 分鐘）。
2. 劇情原創，不要涉及政治、種族、宗教、色情或仇恨內容。
3. 只輸出一個 YAML 程式碼區塊，不要加任何說明文字。
4. 嚴格照下面的格式：

```yaml
title: 影片標題（20 字以內）
characters:
  角色代號:            # 英文小寫，例如 boss、me
    asset: 素材名稱     # 只能從這些選：{assets}
    voice: 聲音         # 只能從這些選：{voices}
    name: 顯示名稱      # 中文
scenes:
  - type: card          # 字卡，用來交代時間、地點或轉場
    text: 主文字
    subtext: 副標（可省略）
  - type: dialog        # 對話
    background: 背景    # 只能從這些選：office、home、street、night、default
    lines:
      - {{ who: 角色代號, emotion: 表情, text: 台詞 }}
```

表情只能用：{emotions}
每句台詞不要超過 30 個字；一個 dialog 場景最多 3 個角色。
"""

DEFAULT_ASSETS = ["wojak", "doomer", "chad", "npc", "boomer", "zoomer", "soyjak", "bloomer", "brainlet", "grug"]
DEFAULT_VOICES = ["zh-TW-HsiaoChenNeural（女）", "zh-TW-HsiaoYuNeural（女）", "zh-CN-YunxiNeural（男）",
                  "zh-CN-YunjianNeural（男）"]


def build_prompt(topic: str = "（在這裡填主題）", lines: int = 12, assets: list[str] | None = None,
                 voices: list[str] | None = None) -> str:
    return TEMPLATE.format(topic=topic.strip() or "（在這裡填主題）", lines=lines,
                           assets="、".join(assets or DEFAULT_ASSETS),
                           voices="、".join(voices or DEFAULT_VOICES),
                           emotions="、".join(EMOTIONS))


def extract_yaml(text: str) -> str:
    """LLM 的回覆常包在 ```yaml ... ``` 裡，把程式碼區塊取出來；沒有區塊就原樣回傳。"""
    import re
    m = re.search(r"```(?:ya?ml)?\s*\n(.*?)```", text, re.S | re.I)
    return m.group(1).strip() + "\n" if m else text
