"""內建腳本產生器：套用開源 Wojak 劇情範本庫（離線可用），並支援本機／開源 LLM API（Ollama 等）。

產生的結果一律為合法的 WojakVideoMaker YAML，並自動通過 load_script_text() 驗證。
"""
from __future__ import annotations

import json
import random
import urllib.error
import urllib.request
from dataclasses import dataclass

import yaml

from .prompt import build_prompt, extract_yaml
from .script import load_script_text


@dataclass(frozen=True)
class ThemeInfo:
    key: str
    label: str
    background: str
    subtitle: str


THEMES: tuple[ThemeInfo, ...] = (
    ThemeInfo("workplace", "職場社畜／加班日常", "office", "週一早上九點，靈魂還沒開機"),
    ThemeInfo("investing", "投資韭菜／股海浮沉", "home",   "買在最高點，賣在起漲點"),
    ThemeInfo("latenight", "深夜 emo／睡前內耗", "night",  "凌晨三點，大腦開始重播黑歷史"),
    ThemeInfo("tech",      "AI 與科技焦慮",      "office", "聽說下禮拜 AI 要取代我的工作"),
    ThemeInfo("fitness",   "健身／自律失敗",     "street", "今天一定開始重訓（第 47 次）"),
    ThemeInfo("daily",     "日常吐槽／生活反轉", "default", "本來以為今天會很平靜"),
)

THEME_MAP: dict[str, ThemeInfo] = {t.key: t for t in THEMES}


def _pick_asset(preferred: list[str], available: set[str] | None, fallback: str) -> str:
    if available:
        for name in preferred:
            if name in available:
                return name
    return preferred[0] if preferred else fallback


def _build_characters(theme_key: str, available_assets: list[str] | None, mouth: bool) -> dict[str, dict]:
    avail = {a.lower() for a in available_assets} if available_assets else None
    m = {"mouth": True} if mouth else {}
    if theme_key == "workplace":
        return {
            "me":   {"asset": _pick_asset(["doomer", "wojak"], avail, "doomer"),
                     "voice": "preset:doomer", "name": "社畜小明", **m},
            "boss": {"asset": _pick_asset(["boomer", "chad", "npc"], avail, "boomer"),
                     "voice": "preset:boss", "name": "主管老王", **m},
            "chad": {"asset": _pick_asset(["chad", "bloomer"], avail, "chad"),
                     "voice": "preset:chad", "name": "準時下班哥", **m},
        }
    if theme_key == "investing":
        return {
            "me":     {"asset": _pick_asset(["wojak", "doomer"], avail, "wojak"),
                       "voice": "preset:doomer", "name": "韭菜阿宅", **m},
            "soy":    {"asset": _pick_asset(["soyjak", "brainlet"], avail, "soyjak"),
                       "voice": "preset:soyjak", "name": "報明牌大師", **m},
            "chad":   {"asset": _pick_asset(["chad", "pepe"], avail, "chad"),
                       "voice": "preset:chad", "name": "定期定額哥", **m},
        }
    if theme_key == "latenight":
        return {
            "me":    {"asset": _pick_asset(["doomer", "wojak"], avail, "doomer"),
                      "voice": "preset:doomer", "name": "失眠阿宅", **m},
            "brain": {"asset": _pick_asset(["brainiak", "soyjak", "npc"], avail, "soyjak"),
                      "voice": "preset:soyjak", "name": "我的大腦", **m},
            "girl":  {"asset": _pick_asset(["doomer_girl", "trad_wife"], avail, "doomer_girl"),
                      "voice": "preset:doomer_girl", "name": "理性內心", **m},
        }
    if theme_key == "tech":
        return {
            "me":     {"asset": _pick_asset(["wojak", "doomer"], avail, "wojak"),
                       "voice": "preset:doomer", "name": "工程師阿宅", **m},
            "zoomer": {"asset": _pick_asset(["zoomer", "soyjak"], avail, "zoomer"),
                       "voice": "preset:zoomer", "name": "AI 狂熱仔", **m},
            "chad":   {"asset": _pick_asset(["chad", "boomer"], avail, "chad"),
                       "voice": "preset:chad", "name": "資深老鳥", **m},
        }
    if theme_key == "fitness":
        return {
            "me":   {"asset": _pick_asset(["wojak", "doomer", "coomer"], avail, "wojak"),
                     "voice": "preset:doomer", "name": "辦卡會員", **m},
            "chad": {"asset": _pick_asset(["chad", "stronkjak"], avail, "chad"),
                     "voice": "preset:chad", "name": "巨巨教練", **m},
            "npc":  {"asset": _pick_asset(["npc", "pepe"], avail, "npc"),
                     "voice": "preset:npc", "name": "宵夜誘惑", **m},
        }
    # daily
    return {
        "me":   {"asset": _pick_asset(["wojak", "doomer"], avail, "wojak"),
                 "voice": "preset:doomer", "name": "阿宅", **m},
        "pal":  {"asset": _pick_asset(["pepe", "soyjak", "npc"], avail, "npc"),
                 "voice": "preset:dongbei", "name": "損友老張", **m},
        "chad": {"asset": _pick_asset(["chad", "bloomer"], avail, "chad"),
                 "voice": "preset:chad", "name": "人生贏家", **m},
    }


def _story_beats(theme_key: str, topic: str, rng: random.Random) -> list[list[dict]]:
    """回傳兩段對話場景的台詞列表（每句含 who, emotion, text）。"""
    t = topic.strip() or THEME_MAP[theme_key].label
    if theme_key == "workplace":
        openers = [
            f"今天的主題是「{t}」，我只希望不要加班。",
            f"一想到「{t}」，我咖啡都還沒喝完就想下班。",
        ]
        return [
            [
                {"who": "me",   "emotion": "sad",     "text": rng.choice(openers)},
                {"who": "boss", "emotion": "smug",    "text": f"小明啊，關於「{t}」，這個很簡單，今天下班前給我。"},
                {"who": "me",   "emotion": "shock",   "text": "主管，現在已經下午五點五十了耶！"},
                {"who": "boss", "emotion": "smile",   "text": "沒關係，我們是大家庭，你慢慢做，我先回家吃飯。"},
                {"who": "me",   "emotion": "cry",     "text": "每次說大家庭，只有我在當孤兒。"},
            ],
            [
                {"who": "chad", "emotion": "neutral", "text": "五點五十九分了，你怎麼還在看電腦？"},
                {"who": "me",   "emotion": "angry",   "text": f"還不是為了「{t}」，主管說今天一定要交！"},
                {"who": "chad", "emotion": "smug",    "text": "我昨天就用範本做完排程寄出了，現在準備去吃燒肉。"},
                {"who": "me",   "emotion": "cry",     "text": "求你教我，下次燒肉我請客！"},
            ],
        ]
    if theme_key == "investing":
        return [
            [
                {"who": "soy",  "emotion": "shock",   "text": f"快看！「{t}」要起飛了，現在不買以後買不起！"},
                {"who": "me",   "emotion": "smile",   "text": "真的嗎？那我把這個月飯錢全部歐印！"},
                {"who": "soy",  "emotion": "smug",    "text": "相信我，穩賺不賠，明天就能看跑車了。"},
                {"who": "me",   "emotion": "cry",     "text": "我剛按完下單，怎麼直接跳水變綠色的？"},
            ],
            [
                {"who": "chad", "emotion": "neutral", "text": f"你又聽消息去追「{t}」了？"},
                {"who": "me",   "emotion": "sad",     "text": "對啊，現在帳面虧到連茶葉蛋都不敢加蛋。"},
                {"who": "chad", "emotion": "smile",   "text": "我每個月固定買大盤，現在睡得比誰都香。"},
                {"who": "soy",  "emotion": "angry",   "text": "那叫技術性回檔！不要慌，把 APP 刪掉就沒虧！"},
                {"who": "me",   "emotion": "cry",     "text": "我已經刪了三次，但還是記得密碼。"},
            ],
        ]
    if theme_key == "latenight":
        return [
            [
                {"who": "me",    "emotion": "sad",     "text": "明天要早起，今晚十二點前一定要睡著。"},
                {"who": "brain", "emotion": "smug",    "text": f"嗨！你還記得「{t}」那件事嗎？我們來檢討一下。"},
                {"who": "me",    "emotion": "shock",   "text": "都過這麼久了，拜託讓我睡覺好不好！"},
                {"who": "brain", "emotion": "smile",   "text": "不行，順便再想一下五年前你說錯的那句話。"},
            ],
            [
                {"who": "girl",  "emotion": "neutral", "text": "其實根本沒有人在意那件事，大家都在滑手機。"},
                {"who": "me",    "emotion": "sad",     "text": "道理我都懂，可是大腦不聽話啊。"},
                {"who": "brain", "emotion": "shock",   "text": "喔對了，現在已經凌晨四點，剩三小時鬧鐘就要響了！"},
                {"who": "me",    "emotion": "cry",     "text": "算了，直接起來吃早餐吧。"},
            ],
        ]
    if theme_key == "tech":
        return [
            [
                {"who": "zoomer", "emotion": "shock",   "text": f"你還沒用過最新的「{t}」嗎？一秒鐘就能搞定全部工作！"},
                {"who": "me",     "emotion": "sad",     "text": "我光是要把環境裝起來，就已經報錯二十次了。"},
                {"who": "zoomer", "emotion": "smug",    "text": "那是因為你沒給它下對咒語，看我的！"},
                {"who": "me",     "emotion": "shock",   "text": "等一下，它怎麼把你的舊檔案全部刪掉了？"},
            ],
            [
                {"who": "chad",   "emotion": "neutral", "text": "所以這就是為什麼改東西前一定要先備份。"},
                {"who": "zoomer", "emotion": "cry",     "text": "我以為它會自動存檔啊！"},
                {"who": "me",     "emotion": "smile",   "text": "突然覺得我這個月還不會被取代了。"},
                {"who": "chad",   "emotion": "smug",    "text": "沒錯，永遠都需要人類來收拾殘局。"},
            ],
        ]
    if theme_key == "fitness":
        return [
            [
                {"who": "me",   "emotion": "smile",   "text": f"從今天開始，我一定要完成「{t}」計畫！"},
                {"who": "chad", "emotion": "smug",    "text": "很好，先來五組深蹲暖身，不要偷懶。"},
                {"who": "me",   "emotion": "shock",   "text": "我才蹲三下，怎麼已經看見人生跑馬燈了？"},
                {"who": "chad", "emotion": "neutral", "text": "那是肌肉在跟你打招呼，繼續！"},
            ],
            [
                {"who": "npc",  "emotion": "smile",   "text": "辛苦練了十分鐘，要不要來一份鹽酥雞配珍奶犒賞自己？"},
                {"who": "me",   "emotion": "cry",     "text": "老闆，大辣不要蒜，珍奶微糖微冰！"},
                {"who": "chad", "emotion": "angry",   "text": "你剛剛消耗的熱量連一口珍珠都不夠抵！"},
                {"who": "me",   "emotion": "smug",    "text": "沒關係，明天開始算第一天。"},
            ],
        ]
    # daily
    return [
        [
            {"who": "me",   "emotion": "neutral", "text": f"我本來以為「{t}」只是件小事。"},
            {"who": "pal",  "emotion": "smug",    "text": "哈哈，每次你說小事的時候，後面都會出大事。"},
            {"who": "me",   "emotion": "angry",   "text": "不要烏鴉嘴！這次我全部都計畫好了！"},
            {"who": "pal",  "emotion": "shock",   "text": "那你怎麼連出門的鑰匙都忘在屋裡了？"},
        ],
        [
            {"who": "chad", "emotion": "smile",   "text": f"放輕鬆，「{t}」這種事笑一笑就過去了。"},
            {"who": "me",   "emotion": "sad",     "text": "可是開鎖師傅說要收我一千五百塊。"},
            {"who": "pal",  "emotion": "smile",   "text": "往好處想，你今天至少有拍片題材了！"},
            {"who": "me",   "emotion": "cry",     "text": "這題材的成本也太高了吧！"},
        ],
    ]


def _expand_lines(base_lines: list[dict], count: int, topic: str, rng: random.Random) -> list[dict]:
    """依指定句數裁切或延伸台詞，不限制最大句數。"""
    if count <= len(base_lines):
        return base_lines[:count]
    chars = list(dict.fromkeys(ln["who"] for ln in base_lines))
    emos = ["neutral", "smile", "sad", "angry", "smug", "shock", "cry"]
    extra_pool = [
        f"說真的，「{topic}」這件事越想越不對勁。",
        "等等，你剛剛說的那句話再講一次？",
        "我早就猜到事情會變成這樣了。",
        "先別急，我們冷靜下來分析一下。",
        "冷靜不了啦，你看這像正常的情況嗎！",
        "其實換個角度想，也許還有轉機。",
        "你每次都這樣講，結果最後還是我收拾。",
        "好吧，這次我承認確實有點失控了。",
        "那接下來到底該怎麼辦？",
        "先喝口水喘一下，再繼續面對現實吧。",
    ]
    out = list(base_lines)
    idx = 0
    while len(out) < count:
        who = chars[idx % len(chars)]
        emo = emos[(idx + rng.randint(0, len(emos) - 1)) % len(emos)]
        text = extra_pool[idx % len(extra_pool)]
        out.append({"who": who, "emotion": emo, "text": text})
        idx += 1
    return out


def generate_offline_yaml(topic: str, theme: str = "workplace", lines: int = 9,
                          assets: list[str] | None = None, mouth: bool = True,
                          seed: int | None = None) -> str:
    """使用內建開源 Wojak 範本引擎離線產生合法 YAML 劇本（台詞句數不設上限）。"""
    theme_key = theme if theme in THEME_MAP else "daily"
    info = THEME_MAP[theme_key]
    rng = random.Random(seed)
    clean_topic = (topic or "").strip() or info.label
    title = clean_topic[:20]

    characters = _build_characters(theme_key, assets, mouth=mouth)
    act1, act2 = _story_beats(theme_key, clean_topic, rng)
    target = max(1, int(lines))
    if target == 1:
        act1 = act1[:1]
        scenes = [
            {"type": "card", "text": title, "subtext": info.subtitle, "duration": 2.2},
            {"type": "dialog", "background": info.background, "lines": act1},
            {"type": "card", "text": "訂閱按讚，下集見！", "subtext": "你也有遇過這種事嗎？留言告訴我", "duration": 2.2},
        ]
    else:
        keep1 = max(1, target // 2)
        keep2 = max(1, target - keep1)
        act1 = _expand_lines(act1, keep1, clean_topic, rng)
        act2 = _expand_lines(act2, keep2, clean_topic, rng)
        scenes = [
            {"type": "card", "text": title, "subtext": info.subtitle, "duration": 2.2},
            {"type": "dialog", "background": info.background, "lines": act1},
            {"type": "card", "text": "五分鐘後……", "duration": 1.6},
            {"type": "dialog", "background": info.background, "lines": act2},
            {"type": "card", "text": "訂閱按讚，下集見！", "subtext": "你也有遇過這種事嗎？留言告訴我", "duration": 2.2},
        ]

    doc = {
        "title": title,
        "characters": characters,
        "scenes": scenes,
    }
    text = yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=200)
    load_script_text(text)  # 保證一定合法
    return text


def generate_llm_yaml(topic: str, base_url: str = "http://localhost:11434/v1",
                      model: str = "qwen2.5:7b", api_key: str = "",
                      lines: int = 10, assets: list[str] | None = None,
                      mouth: bool = True, timeout: int = 90) -> str:
    """呼叫開源／本機 OpenAI 相容 LLM API（如 Ollama、LM Studio、Groq）產生劇本 YAML。"""
    prompt_text = build_prompt(topic, lines=lines, assets=assets)
    if mouth:
        prompt_text += "\n另外：請在每個角色的設定中加上 `mouth: true`。\n"
    endpoint = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model.strip(),
        "messages": [
            {"role": "system", "content": "你是繁體中文 Wojak 迷因短劇編劇，只輸出合法 YAML 程式碼區塊。"},
            {"role": "user", "content": prompt_text},
        ],
        "temperature": 0.8,
    }
    headers = {"Content-Type": "application/json"}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    req = urllib.request.Request(endpoint, data=json.dumps(payload).encode("utf-8"),
                                 headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as e:
        raise RuntimeError(f"無法連線到開源 LLM 服務（{endpoint}）：{e}") from e
    except Exception as e:
        raise RuntimeError(f"呼叫 LLM 失敗：{e}") from e

    choices = body.get("choices") or []
    if not choices:
        raise RuntimeError("LLM 沒有回傳內容")
    content = choices[0].get("message", {}).get("content", "")
    extracted = extract_yaml(content)
    load_script_text(extracted)  # 驗證格式；若不合法會丟 ScriptError
    return extracted
